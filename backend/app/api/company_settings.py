from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, field_validator
from sqlalchemy.orm import Session
from typing import Optional

from app.core.security import get_current_user, require_admin
from app.database import get_db
from app.models.company_setting import CompanySetting
from app.models.user import User

router = APIRouter(prefix="/company-settings", tags=["CompanySettings"])

DEFAULT_POSITION = "Генеральный директор"


class CompanySettingsBase(BaseModel):
    company_name: str = ""
    director_position: str = DEFAULT_POSITION
    director_name: str = ""
    # Порог переработки в минутах (общий для всех графиков). 0 = считать любую переработку.
    overtime_threshold: int = 0
    # Роли согласования табеля (id пользователей; NULL — роль не назначена)
    hr_manager_id: Optional[int] = None
    security_specialist_id: Optional[int] = None
    # Настройки печати табелей
    print_font_fio: int = 17
    print_font_table: int = 13
    print_font_summary: int = 12
    print_width_summary_base: int = 35
    print_coef_summary: Optional[dict] = None
    print_zebra_color: str = "#a3a1a1"
    print_width_fio_coef: float = 9.0
    print_row_height_coef: float = 1.0
    print_zebra_enabled: bool = True
    print_weekend_color: str = "#f0f0f0"
    print_weekend_enabled: bool = True

    @field_validator("company_name", "director_name", "director_position")
    @classmethod
    def strip_and_validate(cls, v: str) -> str:
        v = (v or "").strip()
        return v

    @field_validator("overtime_threshold")
    @classmethod
    def validate_threshold(cls, v: int) -> int:
        v = int(v or 0)
        if v < 0:
            raise ValueError("Порог переработки не может быть отрицательным")
        return v


class CompanySettingsUpdate(CompanySettingsBase):
    pass


class CompanySettingsOut(CompanySettingsBase):
    id: int
    # ФИО назначенных ролевых пользователей (для отображения в интерфейсе)
    hr_manager_name: Optional[str] = None
    security_specialist_name: Optional[str] = None

    class Config:
        from_attributes = True


def _get_or_create(db: Session) -> CompanySetting:
    settings = db.query(CompanySetting).order_by(CompanySetting.id).first()
    if settings is None:
        settings = CompanySetting(
            company_name="",
            director_position=DEFAULT_POSITION,
            director_name="",
            overtime_threshold=0,
        )
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def get_overtime_threshold(db: Session) -> int:
    """Общий порог переработки (минуты) из настроек системы.

    Используется при расчёте сверхурочных в фактическом табеле и отчётах.
    0 = считать любую переработку (старое поведение).
    """
    settings = db.query(CompanySetting).order_by(CompanySetting.id).first()
    return int(getattr(settings, "overtime_threshold", 0) or 0) if settings else 0


def apply_overtime_threshold(fact_hours: float, base_hours: float, threshold_minutes: int) -> float:
    """Сверхурочные с учётом порога: если переработка (в минутах) <= порога — 0.

    Порог 0 = старое поведение (считается любое превышение).
    """
    raw_ot_hours = (fact_hours or 0.0) - (base_hours or 0.0)
    if raw_ot_hours <= 0:
        return 0.0
    if threshold_minutes and round(raw_ot_hours * 60, 6) <= threshold_minutes:
        return 0.0
    return max(0.0, round(raw_ot_hours, 2))


def _settings_out(settings: CompanySetting) -> CompanySettingsOut:
    """Сериализация настроек с ФИО назначенных ролевых пользователей."""
    out = CompanySettingsOut.model_validate(settings)
    if settings.hr_manager:
        out.hr_manager_name = settings.hr_manager.full_name or settings.hr_manager.username
    if settings.security_specialist:
        out.security_specialist_name = (
            settings.security_specialist.full_name or settings.security_specialist.username
        )
    return out


@router.get("/", response_model=CompanySettingsOut)
def read_company_settings(db: Session = Depends(get_db),
                          user: User = Depends(get_current_user)):
    """Чтение настроек предприятия — всем авторизованным (нужно для отчётов/шапок)."""
    return _settings_out(_get_or_create(db))


@router.put("/", response_model=CompanySettingsOut)
def update_company_settings(payload: CompanySettingsUpdate,
                            db: Session = Depends(get_db),
                            user: User = Depends(require_admin)):
    """Сохранение настроек — только Администратор."""
    if not payload.company_name:
        raise HTTPException(status_code=400, detail="Название предприятия обязательно")
    if not payload.director_name:
        raise HTTPException(status_code=400, detail="ФИО руководителя обязательно")
    if not payload.director_position:
        payload.director_position = DEFAULT_POSITION

    # Ролевые пользователи согласования должны существовать
    for field, uid in (("hr_manager_id", payload.hr_manager_id),
                       ("security_specialist_id", payload.security_specialist_id)):
        if uid is not None and not db.get(User, uid):
            raise HTTPException(status_code=400, detail="Пользователь для роли согласования не найден")

    settings = _get_or_create(db)
    settings.company_name = payload.company_name
    settings.director_position = payload.director_position
    settings.director_name = payload.director_name
    settings.overtime_threshold = payload.overtime_threshold
    settings.hr_manager_id = payload.hr_manager_id
    settings.security_specialist_id = payload.security_specialist_id
    # Настройки печати
    settings.print_font_fio = payload.print_font_fio
    settings.print_font_table = payload.print_font_table
    settings.print_font_summary = payload.print_font_summary
    settings.print_width_summary_base = payload.print_width_summary_base
    settings.print_coef_summary = payload.print_coef_summary
    settings.print_zebra_color = payload.print_zebra_color
    settings.print_width_fio_coef = payload.print_width_fio_coef
    settings.print_row_height_coef = payload.print_row_height_coef
    settings.print_zebra_enabled = payload.print_zebra_enabled
    settings.print_weekend_color = payload.print_weekend_color
    settings.print_weekend_enabled = payload.print_weekend_enabled
    db.commit()
    db.refresh(settings)
    return _settings_out(settings)
