import calendar
import re
from datetime import date, datetime, timedelta
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, field_validator
from sqlalchemy import String, func, or_
from sqlalchemy.orm import Session
from typing import Dict, List, Optional

from app.core.security import (
    allowed_department_id_set,
    can_manage_tabels,
    can_see_all_tabels,
    check_department_access,
    get_current_user,
    is_admin_user,
    require_admin,
    require_timesheet_inspector,
)
from app.database import get_db
from app.models.company_setting import CompanySetting
from app.models.department import Department
from app.models.employee import Employee
from app.models.tabel import Tabel, TabelEntry
from app.models.time_code import TimeCode
from app.models.user import User
from app.models.timesheet_record import TimesheetRecord

router = APIRouter(prefix="/tabels", tags=["Tabels"])

NUMERIC_RE = re.compile(r"^\d{1,2}([.,]\d{1,2})?$")  # часы: >0 и <= 23.59 (точность до сотых)
# Числовые коды из справочника допускаются как значения ячейки наравне с текстовыми
CODE_NUMERIC_RE = re.compile(r"^\d+[.,]?\d*$")


def validate_day_value(value: str, valid_codes: set[str]) -> str:
    """Значение ячейки: только код из справочника «Коды часов» (в т.ч. числовые, напр. «8с», «8н»)
    либо число часов >0 и <=23.59 (для совместимости со старыми данными)."""
    v = value.strip()
    if not v:
        return ""
    codes_lower = {c.lower() for c in valid_codes}
    # сначала проверяем точное совпадение с кодом справочника (важно для «8н», «8с» и т.п.)
    if v.lower() in codes_lower:
        return v
    if NUMERIC_RE.match(v):
        num = float(v.replace(",", "."))
        if num <= 0:
            raise ValueError(f"«{v}»: значение должно быть больше 0")
        if num > 23.59:
            raise ValueError(f"«{v}»: значение не может быть больше 23.59")
        return f"{num:.2f}".rstrip("0").rstrip(".")
    raise ValueError(f"«{v}»: выберите значение из списка «Коды часов»")


def entry_days(entry: TabelEntry, days_in_month: int) -> Dict[int, str]:
    return {d: getattr(entry, f"day_{d}") or "" for d in range(1, days_in_month + 1)}


class TabelOut(BaseModel):
    id: int
    year: int
    month: int
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    comment: Optional[str] = None
    responsible_user_id: int
    responsible_user_name: Optional[str] = None
    employees_count: int = 0

    # ─── Согласование табеля ───
    created_by: Optional[int] = None
    created_by_name: Optional[str] = None
    hr_approved: bool = False
    hr_approved_by: Optional[int] = None
    hr_approved_by_name: Optional[str] = None
    hr_approved_at: Optional[str] = None
    security_approved: bool = False
    security_approved_by: Optional[int] = None
    security_approved_by_name: Optional[str] = None
    security_approved_at: Optional[str] = None
    current_state: str = "draft"  # draft / hr_approved / fully_approved

    class Config:
        from_attributes = True


def _user_display(u: Optional[User]) -> Optional[str]:
    if not u:
        return None
    return u.full_name or u.username


def _user_position(db: Session, user_id: Optional[int]) -> Optional[str]:
    """Должность пользователя: ищем запись сотрудника (employees) с таким же
    ФИО — должность хранится именно там (в модели User поля position нет)."""
    if not user_id:
        return None
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        return None
    name = (user.full_name or "").strip()
    if name:
        # Нормализация ФИО на стороне Python (lower + collapse пробелов) —
        # надёжнее SQL func.lower/func.trim.
        norm = " ".join(name.lower().split())
        for emp in db.query(Employee).filter(Employee.full_name.isnot(None)).all():
            if " ".join((emp.full_name or "").lower().split()) == norm:
                if (emp.position or "").strip():
                    return emp.position.strip()
    return None


def approval_fields(tabel: Tabel) -> dict:
    """Общие поля согласования для TabelOut/TabelDetailOut."""
    return {
        "created_by": tabel.created_by,
        "created_by_name": _user_display(tabel.creator),
        "hr_approved": bool(tabel.hr_approved),
        "hr_approved_by": tabel.hr_approved_by,
        "hr_approved_by_name": _user_display(tabel.hr_approver),
        "hr_approved_at": tabel.hr_approved_at.isoformat() if tabel.hr_approved_at else None,
        "security_approved": bool(tabel.security_approved),
        "security_approved_by": tabel.security_approved_by,
        "security_approved_by_name": _user_display(tabel.security_approver),
        "security_approved_at": tabel.security_approved_at.isoformat() if tabel.security_approved_at else None,
        "current_state": tabel.state,
    }


class TabelCreate(BaseModel):
    year: int
    month: int
    department_id: Optional[int] = None
    responsible_user_id: Optional[int] = None


class CopyTabelRequest(BaseModel):
    source_id: int
    new_month: int
    new_year: int

    @field_validator("new_month")
    @classmethod
    def _validate_month(cls, v: int) -> int:
        if not (1 <= v <= 12):
            raise ValueError("Некорректный месяц (ожидается 1..12)")
        return v


class DocumentBrief(BaseModel):
    """Краткая сводка активного документа для автозаполнения табеля."""
    id: int
    employee_id: int
    doc_type: str
    title: str = ""
    code: str
    hours: Optional[float] = None   # часы события (из выбранного «Кода часов»)
    start_date: date
    end_date: date


class EntryRow(BaseModel):
    employee_id: int
    full_name: str
    tab_number: str
    days: Dict[int, str]
    # Ручные итоговые колонки «КДУ» (0..5, точность до сотых)
    kdu_work_days: Optional[float] = None
    kdu_weekend_days: Optional[float] = None
    # Резервная норма часов в день из сотрудника (fallback, если график не назначен); NULL => 8
    norm_hours: Optional[float] = None
    # Должность сотрудника (из модели Employee; колонка «Должность» при импорте Excel)
    position: Optional[str] = None
    # График работы сотрудника (для норм по дням недели)
    schedule_id: Optional[int] = None
    # Норма часов для каждого дня месяца {1: 8.25, ...}; пустой dict => нет графика (используйте fallback)
    day_norms: Dict[int, float] = {}
    # «Код для автозаполнения» из графика по дням месяца {1: "8ч15м", 6: "В", ...}
    # (день недели -> auto_fill_code; дни без кода отсутствуют в словаре)
    day_auto_codes: Dict[int, str] = {}
    accounting_type: str = "daily"  # 'daily' | 'summed' (суммированный учёт, вахта)

    @field_validator("full_name", "tab_number", mode="before")
    @classmethod
    def _none_to_empty(cls, v):
        # старые записи могут содержать NULL — не роняем ответ валидацией
        return "" if v is None else v


class TabelDetailOut(BaseModel):
    id: int
    year: int
    month: int
    days_in_month: int
    month_norm_hours: float = 0.0  # Месячная норма часов по производственному календарю (для суммированного учёта)
    department_id: Optional[int] = None
    department_name: Optional[str] = None
    comment: Optional[str] = None
    responsible_user_id: int
    responsible_user_name: Optional[str] = None
    entries: List[EntryRow]
    # подсветка нерабочих дней: номера дней месяца (1..days_in_month)
    weekend_days: List[int] = []
    holiday_days: List[int] = []
    holiday_names: Dict[int, str] = {}
    # Активные «Документы и приказы», пересекающиеся с месяцем табеля.
    # Используются автозаполнением: дни события заполняются кодом документа
    # (приоритет над графиком работы).
    documents: List[DocumentBrief] = []

    # ─── Согласование табеля ───
    created_by: Optional[int] = None
    created_by_name: Optional[str] = None
    created_by_position: Optional[str] = None  # должность составившего табель (для печати Т-13)
    created_at: Optional[str] = None
    hr_approved: bool = False
    hr_approved_by: Optional[int] = None
    hr_approved_by_name: Optional[str] = None
    hr_approved_at: Optional[str] = None
    security_approved: bool = False
    security_approved_by: Optional[int] = None
    security_approved_by_name: Optional[str] = None
    security_approved_at: Optional[str] = None
    current_state: str = "draft"  # draft / hr_approved / fully_approved
    can_edit: bool = True         # может ли текущий пользователь редактировать
    edit_reason: str = ""         # почему редактирование запрещено (если запрещено)


class CellUpdate(BaseModel):
    employee_id: int
    day: int
    value: str


class KduUpdate(BaseModel):
    """Ручное значение итоговой колонки КДУ (0..5, точность до сотых)."""
    employee_id: int
    field: str  # 'kdu_work_days' | 'kdu_weekend_days'
    value: Optional[float] = None

    @field_validator("value")
    @classmethod
    def _clamp(cls, v):
        if v is None:
            return None
        # Нормализация как на фронтенде (clampKdu): округляем до сотых и
        # обрезаем до диапазона 0..5. Это защищает колонки NUMERIC(4,2) от
        # переполнения и гарантирует, что сохранённое значение совпадает с тем,
        # что ввёл пользователь (значения вне диапазона приходят, например, из
        # sendBeacon-автосохранения со старых версий страницы).
        v = round(float(v), 2)
        return min(5.0, max(0.0, v))

    @field_validator("field")
    @classmethod
    def _allowed_field(cls, v):
        if v not in ("kdu_work_days", "kdu_weekend_days"):
            raise ValueError("Недопустимое поле КДУ")
        return v


class EntriesAdd(BaseModel):
    employee_ids: List[int]

class FillByDocumentsRequest(BaseModel):
    overwrite: bool = False  # Если True, перезаписывать уже заполненные ячейки


# ---------- вспомогательные ----------

def _get_tabel_or_404(tabel_id: int, db: Session) -> Tabel:
    tabel = db.get(Tabel, tabel_id)
    if not tabel:
        raise HTTPException(status_code=404, detail="Табель не найден")
    return tabel


def _can_access(tabel: Tabel, user: User, db: Session = None) -> bool:
    # ЭТАП 9: инспектор/владелец табеля определяется новыми полями role/can_*
    from app.core.security import is_inspector, allowed_department_id_set

    if is_inspector(user):
        return True
    
    # Роль viewer: доступ только к табелям назначенных подразделений
    if user.role == "viewer":
        allowed = allowed_department_id_set(user, db)
        if allowed is None:
            return False  # viewer без назначенных подразделений
        return tabel.department_id in allowed
    
    # Право «Заполнение табелей» (can_approve) даёт доступ ко всем табелям
    if user.can_approve:
        return True
    
    # Остальные роли: доступ по подразделению
    allowed = allowed_department_id_set(user, db)
    if allowed is None:
        return True  # все подразделения
    return tabel.department_id in allowed


def _get_settings(db: Session) -> CompanySetting:
    """Настройки предприятия (создаёт запись по умолчанию при необходимости)."""
    from app.api.company_settings import _get_or_create
    return _get_or_create(db)


def get_tabel_edit_access(tabel: Tabel, user: User, db: Session):
    """Права редактирования табеля с учётом workflow согласования.

    Возвращает (can_edit: bool, reason: str):
      - fully_approved (проверено СБ) — только специалист СБ
        (СБ может вносить финальные правки даже после своей проверки);
      - hr_approved (проверен кадровиком) — начальник отдела кадров + специалист СБ
        (создатель больше не может редактировать);
      - draft — создатель табеля (для старых табелей — ответственный)
        + начальник отдела кадров + специалист СБ.
    """
        # Роль viewer: только просмотр, без редактирования
    if user.role == "viewer":
        return False, "Роль 'Просмотр табелей' — только просмотр"
    settings = _get_settings(db)
    is_hr_manager = bool(settings) and settings.hr_manager_id == user.id
    is_security = bool(settings) and settings.security_specialist_id == user.id
    is_creator = tabel.author_id == user.id
    if is_admin_user(user):
        return True, ""

    if tabel.security_approved:
        # Состояние 3: финальное — только СБ
        if is_security:
            return True, ""
        # Администратор может разблокировать табель, сняв проверку СБ
        if is_admin_user(user):
            return True, ""
        return False, ("Табель проверен службой безопасности — "
                       "редактировать может только специалист СБ")
    if tabel.hr_approved:
        # Состояние 2: проверено кадровиком — кадровик + СБ
        if is_hr_manager or is_security:
            return True, ""
        return False, ("Табель проверен начальником отдела кадров — "
                       "редактировать могут только кадровик или специалист СБ")
    # Состояние 1: черновик — создатель + кадровик + СБ
    if is_creator or is_hr_manager or is_security:
        return True, ""
    return False, ("Табель не проверен — редактировать могут только создатель, "
                   "начальник отдела кадров или специалист СБ")


def _check_edit_access(tabel: Tabel, user: User, db: Session = None):
    """Редактировать/удалять табель может его ответственный (в т.ч. роль «Пользователь»),
    инспектор табелей, а также назначенные кадровик/специалист СБ (с учётом workflow)."""
    if not _can_access(tabel, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к этому табелю")
    # Назначенные роли согласования могут редактировать табель согласно workflow
    settings = _get_settings(db) if db is not None else None
    is_approval_role = bool(settings) and user.id in (
        settings.hr_manager_id, settings.security_specialist_id)
    if (tabel.responsible_user_id != user.id
            and not can_manage_tabels(user)
            and not is_approval_role):
        raise HTTPException(status_code=403, detail="Табель может редактировать только ответственный")
    # ─── Workflow согласования ───
    if db is not None:
        can_edit, reason = get_tabel_edit_access(tabel, user, db)
        if not can_edit:
            raise HTTPException(status_code=403, detail=reason)


def _check_access(tabel: Tabel, user: User, db: Session = None):
    if not _can_access(tabel, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к этому табелю")
    # Заполненные табели нельзя менять в обход прав редактирования
    if db is not None:
        can_edit, reason = get_tabel_edit_access(tabel, user, db)
        if not can_edit:
            raise HTTPException(status_code=403, detail=reason)


def _check_write_access(tabel: Tabel, user: User, db: Session):
    """Права на изменение содержимого табеля (cells/kdu/сотрудники)."""
    _check_access(tabel, user, db)
    
    # Роль viewer: запрет на любые изменения
    if user.role == "viewer":
        raise HTTPException(status_code=403, detail="Роль 'Просмотр табелей' — только просмотр")


def _valid_codes(db: Session) -> set[str]:
    return {c.code for c in db.query(TimeCode).filter(TimeCode.is_active == True).all()}  # noqa: E712


# ---------- эндпоинты ----------
# ВАЖНО: статические пути (/search/employees) объявляются ДО динамических
# (/{tabel_id}), иначе FastAPI подставит "search" в параметр tabel_id -> 422.

@router.get("/search/employees", response_model=List[dict])
def search_employees(q: str = Query("", min_length=0),
                     limit: int = Query(50, description="Максимум записей (50..1000)"),
                     db: Session = Depends(get_db),
                     user: User = Depends(get_current_user)):
    """Поиск сотрудников по фамилии/табельному для выпадающего списка.

    Роль «Пользователь» видит только сотрудников своих подразделений
    (права задаёт администратор в справочнике «Пользователи»).
    """
    query = db.query(Employee)
    allowed = allowed_department_id_set(user, db)
    if allowed is not None:
        if not allowed:
            return []
        query = query.filter(Employee.department_id.in_(allowed))
    term = q.strip()
    if term:
        # Регистронезависимый поиск по подстроке (роман находит и «Романов»,
        # и «Бельков Роман»), с нормализацией Ё->Е. Поля: ФИО, табельный номер,
        # название подразделения.
        norm = lambda expr: func.lower(func.replace(expr, 'Ё', 'Е'))
        like = f"%{term.lower().replace('ё', 'е')}%"
        query = query.outerjoin(Department, Employee.department_id == Department.id).filter(
            or_(
                norm(Employee.full_name).like(like),
                norm(func.cast(Employee.tab_number, String)).like(like),
                norm(Department.name).like(like),
            )
        )
    limit = max(50, min(int(limit), 1000))
    emps = query.order_by(Employee.full_name).limit(limit).all()
    return [
        {"id": e.id, "full_name": e.full_name, "tab_number": e.tab_number,
         "department_name": e.department.name if e.department else None}
        for e in emps
    ]


@router.get("/", response_model=List[TabelOut])
def list_tabels(
    year: Optional[int] = Query(None),
    month: Optional[int] = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Список табелей.

    Обычный сотрудник видит только табели, где он ответственный.
    Администратор/кадровик с ролью «Инспектор табелей» видит все табели.
    """
    q = db.query(Tabel)
    # ЭТАП 9: все табели видят роли admin/hr/inspector/accountant, scope 'all'
    # или флаг can_view_all_tabels; остальные — только свои (ответственный).
    if can_see_all_tabels(user):
        pass  # все табели
    elif user.role == "viewer":
        # viewer видит только табели назначенных подразделений
        from app.core.security import allowed_department_id_set
        allowed = allowed_department_id_set(user, db)
        if not allowed:
            # viewer без назначенных подразделений — пустой список
            q = q.filter(Tabel.id == -1)
        else:
            q = q.filter(Tabel.department_id.in_(allowed))
    else:
        q = q.filter(Tabel.responsible_user_id == user.id)
    if year:
        q = q.filter(Tabel.year == year)
    if month:
        q = q.filter(Tabel.month == month)

    result = []
    for t in q.order_by(Tabel.year.desc(), Tabel.month.desc()).all():
        result.append(TabelOut(
            id=t.id,
            year=t.year,
            month=t.month,
            department_id=t.department_id,
            department_name=t.department.name if t.department else None,
            comment=t.comment,
            responsible_user_id=t.responsible_user_id,
            responsible_user_name=t.responsible_user.full_name or t.responsible_user.username if t.responsible_user else None,
            employees_count=db.query(TabelEntry).filter(TabelEntry.tabel_id == t.id).count(),
            **approval_fields(t),
        ))
    return result


@router.post("/", response_model=TabelOut)
def create_tabel(payload: TabelCreate, db: Session = Depends(get_db),
                 user: User = Depends(require_timesheet_inspector)):
    """Создать табель — могут инспекторы табелей и роль «Пользователь».

    Пользователь без прав на все подразделения может создавать табели
    только для своих подразделений.
    """
    if not (1 <= payload.month <= 12):
        raise HTTPException(status_code=400, detail="Некорректный месяц")
    check_department_access(user, db, payload.department_id)
    existing = db.query(Tabel).filter(
        Tabel.year == payload.year,
        Tabel.month == payload.month,
        Tabel.department_id == payload.department_id,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Табель за этот период/подразделение уже существует")

    responsible_id = payload.responsible_user_id or user.id
    if not db.get(User, responsible_id):
        raise HTTPException(status_code=400, detail="Ответственный пользователь не найден")

    tabel = Tabel(year=payload.year, month=payload.month,
                  department_id=payload.department_id, responsible_user_id=responsible_id,
                  created_by=user.id)  # создатель табеля (workflow согласования)
    db.add(tabel)
    db.commit()
    db.refresh(tabel)
    return TabelOut(
        id=tabel.id, year=tabel.year, month=tabel.month,
        department_id=tabel.department_id,
        department_name=tabel.department.name if tabel.department else None,
        responsible_user_id=tabel.responsible_user_id,
        responsible_user_name=tabel.responsible_user.full_name or tabel.responsible_user.username,
        employees_count=0,
        **approval_fields(tabel),
    )


@router.post("/copy", response_model=TabelOut)
def copy_tabel(payload: CopyTabelRequest, db: Session = Depends(get_db),
               user: User = Depends(require_timesheet_inspector)):
    """Скопировать табель на новый месяц.

    Переносятся: подразделение, ответственный и список сотрудников (TabelEntry).
    НЕ переносятся: ежедневные данные (часы/коды по дням) и значения КДУ —
    это новый расчётный период, все ячейки остаются пустыми.
    Доступ: новая система прав (role admin/hr/manager/inspector или can_approve).
    """
    # 1. Исходный табель
    source = db.query(Tabel).filter(Tabel.id == payload.source_id).first()
    if not source:
        raise HTTPException(status_code=404, detail="Исходный табель не найден")
    # Просмотр исходного табеля должен быть разрешён копирующему
    if not _can_access(source, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к исходному табелю")
    # Права на подразделение результата
    check_department_access(user, db, source.department_id)

    # 2. Не существует ли уже табель за новый период в этом подразделении
    existing = db.query(Tabel).filter(
        Tabel.department_id == source.department_id,
        Tabel.month == payload.new_month,
        Tabel.year == payload.new_year,
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Табель за {payload.new_month}/{payload.new_year} "
                   f"в этом подразделении уже существует (id={existing.id})",
        )

    # 3. Новый табель (метаданные из исходного, статус — черновик)
    new_tabel = Tabel(
        department_id=source.department_id,
        month=payload.new_month,
        year=payload.new_year,
        responsible_user_id=source.responsible_user_id,
        created_by=user.id,
        # Ежедневные данные нового периода пусты, согласование сбрасывается
        hr_approved=False,
        security_approved=False,
    )
    db.add(new_tabel)
    db.flush()  # получаем new_tabel.id

    # 4. Копируем сотрудников БЕЗ значений по дням и КДУ
    source_entries = (db.query(TabelEntry)
                      .filter(TabelEntry.tabel_id == source.id)
                      .order_by(TabelEntry.position, TabelEntry.id)
                      .all())
    for entry in source_entries:
        # Проверяем, что сотрудник ещё существует (защита от «висячих» ссылок)
        if not db.get(Employee, entry.employee_id):
            continue
        db.add(TabelEntry(
            tabel_id=new_tabel.id,
            employee_id=entry.employee_id,
            position=entry.position,
            # day_1..day_31, kdu_* НЕ копируются — новый период
        ))

    db.commit()
    db.refresh(new_tabel)
    return TabelOut(
        id=new_tabel.id, year=new_tabel.year, month=new_tabel.month,
        department_id=new_tabel.department_id,
        department_name=new_tabel.department.name if new_tabel.department else None,
        responsible_user_id=new_tabel.responsible_user_id,
        responsible_user_name=(new_tabel.responsible_user.full_name
                               or new_tabel.responsible_user.username)
                              if new_tabel.responsible_user else None,
        employees_count=len(source_entries),
        **approval_fields(new_tabel),
    )


@router.get("/{tabel_id}", response_model=TabelDetailOut)
def get_tabel(tabel_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    tabel = _get_tabel_or_404(tabel_id, db)
    # Просмотр табеля — доступ по ролям; права на редактирование возвращаются
    # в полях can_edit/edit_reason (workflow согласования НЕ блокирует просмотр)
    if not _can_access(tabel, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к этому табелю")
    dim = calendar.monthrange(tabel.year, tabel.month)[1]
    # Нормы часов по дням недели из графиков работы (0=Пн ... 6=Вс)
    from app.models.work_schedule import WorkScheduleDay
    sched_ids = {e.employee.schedule_id for e in tabel.entries
                 if e.employee and e.employee.schedule_id}
    schedule_norms: Dict[int, Dict[int, float]] = {}
    schedule_codes: Dict[int, Dict[int, str]] = {}
    if sched_ids:
        from app.api.schedules import _day_norm
        rows = db.query(WorkScheduleDay).filter(WorkScheduleDay.schedule_id.in_(sched_ids)).all()
        # Тип учёта по каждому графику (для суммированного расчёта сверхурочки)
        from app.models.work_schedule import WorkSchedule
        schedule_acc_type: Dict[int, str] = {
            s.id: (s.accounting_type or "daily")
            for s in db.query(WorkSchedule).filter(WorkSchedule.id.in_(sched_ids)).all()
        } if sched_ids else {}
        for r in rows:
            schedule_norms.setdefault(r.schedule_id, {})[r.day_of_week] = _day_norm(r)
            # «Код для автозаполнения» из графика (пустой не сохраняем)
            ac = (getattr(r, "auto_fill_code", None) or "").strip()
            if ac:
                schedule_codes.setdefault(r.schedule_id, {})[r.day_of_week] = ac

    emp_ids = [e.employee_id for e in tabel.entries]
    m_start = date(tabel.year, tabel.month, 1)
    m_end = date(tabel.year, tabel.month, dim)
        # Праздники для предпраздничных (сокращённых) дней
    from app.models.holiday_calendar import HolidayCalendar
    holidays_set = {
        r[0] for r in db.query(HolidayCalendar.date)
        .filter(HolidayCalendar.is_holiday.is_(True))
        .all()
    }

    # Праздники для предпраздничных (сокращённых) дней
    from app.models.holiday_calendar import HolidayCalendar
    holidays_set = {
        r[0] for r in db.query(HolidayCalendar.date)
        .filter(HolidayCalendar.is_holiday.is_(True))
        .all()
    }

    # === Расчёт месячной нормы для суммированного учёта из таблицы норм ===
    from app.models.month_norm import MonthNorm
    month_norm = db.query(MonthNorm).filter(
        MonthNorm.year == tabel.year,
        MonthNorm.month == tabel.month
    ).first()
    month_norm_hours_val = float(month_norm.norm_hours) if month_norm else 0.0
    # ===========================================================================
    # ===========================================================================

    # ==============================================================================
    # 1. ЗАГРУЖАЕМ ДОКУМЕНТЫ И ФАКТИЧЕСКИЕ ЧАСЫ ДО ЦИКЛА entries
    #    (исправление UnboundLocalError: documents_brief использовалась в цикле,
    #     а инициализировалась только после него)
    # ==============================================================================
    # Активные «Документы и приказы», пересекающиеся с месяцем табеля —
    # для автозаполнения (дни события заполняются кодом документа).
    from app.models.document import Document
    doc_rows = db.query(Document).filter(
        Document.is_active.is_(True),
        Document.start_date <= m_end,
        Document.end_date >= m_start,
    ).order_by(Document.start_date).all()
    documents_brief = [
        DocumentBrief(
            id=d.id, employee_id=d.employee_id, doc_type=d.doc_type,
            title=d.title or "", code=d.code,
            hours=float(d.hours) if d.hours is not None else None,
            start_date=d.start_date, end_date=d.end_date,
        ) for d in doc_rows
    ]

    # ==============================================================================
    # 2. ФОРМИРУЕМ СПИСОК СОТРУДНИКОВ (entries)
    # ==============================================================================
    entries = []
    for e in sorted(tabel.entries, key=lambda x: (x.position or 0, x.id)):
        emp = e.employee
        
        # Нормы часов по дням недели из графиков работы (оставляем как было)
        day_norms: Dict[int, float] = {}
        day_auto_codes: Dict[int, str] = {}
        if emp and emp.schedule_id and emp.schedule_id in schedule_norms:
            norms_by_dow = schedule_norms[emp.schedule_id]
            codes_by_dow = schedule_codes.get(emp.schedule_id, {})
            for d in range(1, dim + 1):
                dow = date(tabel.year, tabel.month, d).weekday()
                day_norms[d] = float(norms_by_dow.get(dow, 0.0))
                                # Предпраздничный день: норма сокращается на 1 час
                if day_norms[d] > 0 and (date(tabel.year, tabel.month, d) + timedelta(days=1)) in holidays_set:
                    day_norms[d] = max(0.0, day_norms[d] - 1.0)
                if dow in codes_by_dow:
                    day_auto_codes[d] = codes_by_dow[dow]
        
        # 2. Формируем days: только то, что сохранено в табеле (коды документов без часов)
        days_dict = {}
        for d in range(1, dim + 1):
            days_dict[d] = getattr(e, f"day_{d}") or ""
            
        entries.append(EntryRow(
            employee_id=e.employee_id,
            full_name=emp.full_name if emp else "",
            tab_number=emp.tab_number if emp else "",
            position=(emp.position or None) if emp else None,
            days=days_dict,  # <-- Используем наш новый словарь
            kdu_work_days=float(e.kdu_work_days) if e.kdu_work_days is not None else None,
            kdu_weekend_days=float(e.kdu_weekend_days) if e.kdu_weekend_days is not None else None,
            norm_hours=float(emp.norm_hours) if (emp and emp.norm_hours is not None) else None,
            schedule_id=emp.schedule_id if emp else None,
            day_norms=day_norms,
            day_auto_codes=day_auto_codes,
            accounting_type=schedule_acc_type.get(emp.schedule_id, "daily") if emp else "daily",
        ))
    can_edit, edit_reason = get_tabel_edit_access(tabel, user, db)
    return TabelDetailOut(
        id=tabel.id, year=tabel.year, month=tabel.month, days_in_month=dim,
        month_norm_hours=month_norm_hours_val,
        department_id=tabel.department_id,
        department_name=tabel.department.name if tabel.department else None,
        comment=tabel.comment,
        responsible_user_id=tabel.responsible_user_id,
        responsible_user_name=tabel.responsible_user.full_name or tabel.responsible_user.username if tabel.responsible_user else None,
        entries=entries,
        documents=documents_brief,
        created_at=tabel.created_at.isoformat() if tabel.created_at else None,
        # Должность составившего табель (для подписи в печатной форме Т-13):
        # создатель, либо ответственный, если created_by не задан.
        created_by_position=_user_position(db, tabel.author_id),
        can_edit=can_edit,
        edit_reason=edit_reason,
        **approval_fields(tabel),
        **nonworking_days_map(tabel.year, tabel.month, dim, db),
    )


# ---------- согласование табеля (workflow) ----------

def _approval_response(tabel: Tabel) -> dict:
    return {
        "ok": True,
        "hr_approved": bool(tabel.hr_approved),
        "security_approved": bool(tabel.security_approved),
        "current_state": tabel.state,
    }


@router.post("/{tabel_id}/approve-hr")
def approve_by_hr(tabel_id: int, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    """Начальник отдела кадров проверяет табель (повторный вызов снимает проверку)."""
    settings = _get_settings(db)
    if not settings or settings.hr_manager_id != user.id:
        raise HTTPException(status_code=403, detail="Только начальник отдела кадров может проверять табель")

    tabel = _get_tabel_or_404(tabel_id, db)
    # Доступ к просмотру табеля тоже нужен (свои подразделения)
    if not _can_access(tabel, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к этому табелю")

    if tabel.security_approved:
        raise HTTPException(status_code=400, detail="Табель уже проверен службой безопасности")

    if tabel.hr_approved:
        # toggle: снимаем свою проверку — табель возвращается в состояние черновика
        tabel.hr_approved = False
        tabel.hr_approved_by = None
        tabel.hr_approved_at = None
    else:
        tabel.hr_approved = True
        tabel.hr_approved_by = user.id
        tabel.hr_approved_at = datetime.utcnow()

    db.commit()
    db.refresh(tabel)
    return _approval_response(tabel)


@router.post("/{tabel_id}/approve-security")
def approve_by_security(tabel_id: int, db: Session = Depends(get_db),
                        user: User = Depends(get_current_user)):
    """Специалист службы безопасности проверяет табель (повторный вызов снимает проверку)."""
    settings = _get_settings(db)
    if not settings or settings.security_specialist_id != user.id:
        raise HTTPException(status_code=403, detail="Только специалист СБ может проверять табель")

    tabel = _get_tabel_or_404(tabel_id, db)
    if not _can_access(tabel, user, db):
        raise HTTPException(status_code=403, detail="Нет доступа к этому табелю")

    if not tabel.hr_approved and not tabel.security_approved:
        raise HTTPException(status_code=400, detail="Сначала табель должен проверить начальник отдела кадров")

    if tabel.security_approved:
        # toggle: СБ снимает свою финальную проверку
        tabel.security_approved = False
        tabel.security_approved_by = None
        tabel.security_approved_at = None
    else:
        tabel.security_approved = True
        tabel.security_approved_by = user.id
        tabel.security_approved_at = datetime.utcnow()

    db.commit()
    db.refresh(tabel)
    return _approval_response(tabel)


@router.get("/{tabel_id}/can-edit")
def can_edit_tabel(tabel_id: int, db: Session = Depends(get_db),
                   user: User = Depends(get_current_user)):
    """Может ли текущий пользователь редактировать табель (учитывает workflow)."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_access(tabel, user)  # только просмотр-доступ
    can_edit, reason = get_tabel_edit_access(tabel, user, db)
    settings = _get_settings(db)
    return {
        "can_edit": can_edit,
        "reason": reason,
        "current_state": tabel.state,
        "is_hr_manager": bool(settings) and settings.hr_manager_id == user.id,
        "is_security": bool(settings) and settings.security_specialist_id == user.id,
        "is_creator": tabel.author_id == user.id,
    }


def nonworking_days_map(year: int, month: int, dim: int, db: Session) -> dict:
    """Выходные и праздники месяца из производственного календаря (holiday_calendars).

    Если календарь за год не загружен — fallback: выходные по пятидневке (сб/вс).
    """
    from app.models.holiday_calendar import HolidayCalendar

    rows = db.query(HolidayCalendar).filter(
        HolidayCalendar.date >= date(year, month, 1),
        HolidayCalendar.date <= date(year, month, dim),
    ).all()
    weekend_days: List[int] = []
    holiday_days: List[int] = []
    holiday_names: Dict[int, str] = {}
    if rows:
        for h in rows:
            if h.is_holiday:
                holiday_days.append(h.date.day)
                if h.description:
                    holiday_names[h.date.day] = h.description
            elif h.is_weekend:
                weekend_days.append(h.date.day)
    else:
        # календарь не загружен — считаем выходные по стандартной пятидневке
        for d in range(1, dim + 1):
            if date(year, month, d).weekday() in (5, 6):
                weekend_days.append(d)
    return {
        "weekend_days": sorted(weekend_days),
        "holiday_days": sorted(holiday_days),
        "holiday_names": holiday_names,
    }


@router.post("/{tabel_id}/employees")
def add_employees(tabel_id: int, payload: EntriesAdd, db: Session = Depends(get_db),
                  user: User = Depends(get_current_user)):
    """Добавить сотрудников в табель (выбор из списка с поиском на фронтенде)."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)
    added = 0
    next_pos = (db.query(func.max(TabelEntry.position)).filter(
        TabelEntry.tabel_id == tabel_id).scalar() or 0) + 1
    for emp_id in payload.employee_ids:
        emp = db.get(Employee, emp_id)
        if not emp:
            continue
        exists = db.query(TabelEntry).filter(
            TabelEntry.tabel_id == tabel_id, TabelEntry.employee_id == emp_id).first()
        if exists:
            continue
        # новый сотрудник добавляется в конец списка — строки «съезжают» вниз
        db.add(TabelEntry(tabel_id=tabel_id, employee_id=emp_id, position=next_pos))
        next_pos += 1
        added += 1
    db.commit()
    return {"added": added}


@router.put("/{tabel_id}/cells")
def update_cells(tabel_id: int, updates: List[CellUpdate], db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Сохранить ячейки табеля. Значение — число часов (0…23.59) или код из справочника."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)
    dim = calendar.monthrange(tabel.year, tabel.month)[1]
    codes = _valid_codes(db)

    errors = []
    cache: Dict[int, Optional[TabelEntry]] = {}
    for up in updates:
        if not (1 <= up.day <= dim):
            errors.append(f"День {up.day} вне диапазона месяца")
            continue
        try:
            value = validate_day_value(up.value, codes)
        except ValueError as ex:
            errors.append(str(ex))
            continue
        key = up.employee_id
        if key not in cache:
            cache[key] = db.query(TabelEntry).filter(
                TabelEntry.tabel_id == tabel_id, TabelEntry.employee_id == key).first()
        entry = cache[key]
        if not entry:
            next_pos = (db.query(func.max(TabelEntry.position)).filter(
                TabelEntry.tabel_id == tabel_id).scalar() or 0) + 1
            entry = TabelEntry(tabel_id=tabel_id, employee_id=key, position=next_pos)
            db.add(entry)
            cache[key] = entry
        setattr(entry, f"day_{up.day}", value)
    db.commit()
    if errors:
        raise HTTPException(status_code=400, detail="; ".join(errors))
    return {"saved": len(updates)}


@router.put("/{tabel_id}/kdu")
def update_kdu(tabel_id: int, updates: List[KduUpdate], db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    """Сохранить ручные значения КДУ (0..5, до сотых) для строк табеля.

    Значения нормализуются так же, как на фронтенде (clampKdu): вне диапазона
    0..5 обрезаются, округляются до сотых. Это защищает колонки NUMERIC(4,2)
    от переполнения и гарантирует, что сохранённое значение совпадает с тем,
    что ввёл пользователь.
    """
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)
    # Кэш записей по employee_id: повторные изменения одного сотрудника
    # применяются к одному объекту (последнее значение побеждает).
    cache: Dict[int, TabelEntry] = {}
    saved = 0
    for up in updates:
        value = up.value
        if value is not None:
            value = min(5.0, max(0.0, float(value)))
            value = round(value + 0.0, 2)
        key = up.employee_id
        if key not in cache:
            entry = db.query(TabelEntry).filter(
                TabelEntry.tabel_id == tabel_id, TabelEntry.employee_id == key).first()
            if not entry:
                raise HTTPException(status_code=404, detail=f"Запись сотрудника {key} не найдена")
            cache[key] = entry
        setattr(cache[key], up.field, value)
        saved += 1
    try:
        db.commit()
    except Exception as exc:  # например, переполнение NUMERIC(4,2) на старых данных
        db.rollback()
        raise HTTPException(status_code=400, detail=f"Не удалось сохранить КДУ: {exc}")
    return {"saved": saved}


@router.post("/{tabel_id}/kdu")
def update_kdu_beacon(tabel_id: int, updates: List[KduUpdate], db: Session = Depends(get_db),
                      user: User = Depends(get_current_user)):
    """Дубликат PUT /kdu для navigator.sendBeacon (закрывает несохранённое КДУ
    при закрытии вкладки; sendBeacon умеет отправлять только POST и не может
    ставить заголовок Authorization — токен передаётся query-параметром)."""
    return update_kdu(tabel_id, updates, db, user)


@router.delete("/{tabel_id}/entries/{employee_id}")
def remove_employee(tabel_id: int, employee_id: int, db: Session = Depends(get_db),
                    user: User = Depends(get_current_user)):
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)
    entry = db.query(TabelEntry).filter(
        TabelEntry.tabel_id == tabel_id, TabelEntry.employee_id == employee_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Запись не найдена")
    db.delete(entry)
    db.commit()
    return {"ok": True}


@router.delete("/{tabel_id}")
def delete_tabel(tabel_id: int, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    """Удалить табель — ответственный (в т.ч. роль «Пользователь») или инспектор табелей."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_edit_access(tabel, user, db)
    for e in list(tabel.entries):
        db.delete(e)
    db.delete(tabel)
    db.commit()
    return {"ok": True}

@router.post("/{tabel_id}/fill-by-documents")
def fill_tabel_by_documents(
    tabel_id: int,
    payload: FillByDocumentsRequest,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Автоматическое заполнение табеля кодами из активных документов и приказов."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)

    m_start = date(tabel.year, tabel.month, 1)
    dim = calendar.monthrange(tabel.year, tabel.month)[1]
    m_end = date(tabel.year, tabel.month, dim)

    # Получаем все активные документы, пересекающиеся с месяцем табеля
    from app.models.document import Document
    docs = db.query(Document).filter(
        Document.is_active.is_(True),
        Document.start_date <= m_end,
        Document.end_date >= m_start
    ).all()

    # Группируем документы по employee_id для быстрого доступа
    docs_by_emp = {}
    for doc in docs:
        if not doc.code:  # Пропускаем документы без кода
            continue
        if doc.employee_id not in docs_by_emp:
            docs_by_emp[doc.employee_id] = []
        docs_by_emp[doc.employee_id].append(doc)

    updated_cells_count = 0
    emp_ids_in_tabel = {entry.employee_id for entry in tabel.entries}

    for emp_id in emp_ids_in_tabel:
        if emp_id not in docs_by_emp:
            continue

        entry = next((e for e in tabel.entries if e.employee_id == emp_id), None)
        if not entry:
            continue

        # Сортируем документы по дате начала (на случай пересечений, приоритет у более ранних)
        emp_docs = sorted(docs_by_emp[emp_id], key=lambda d: d.start_date)

        for doc in emp_docs:
            # Определяем пересечение периода документа и дней текущего месяца табеля
            # day 1 соответствует m_start
            start_day = max(1, (doc.start_date - m_start).days + 1)
            end_day = min(dim, (doc.end_date - m_start).days + 1)

            if start_day > end_day:
                continue  # Документ не попадает в этот месяц

            for day in range(start_day, end_day + 1):
                current_val = getattr(entry, f"day_{day}", "") or ""
                
                # Если ячейка не пустая и мы не разрешили перезапись — пропускаем
                if current_val and not payload.overwrite:
                    continue

                setattr(entry, f"day_{day}", doc.code)
                updated_cells_count += 1

    if updated_cells_count > 0:
        db.commit()

    return {
        "ok": True,
        "filled_count": updated_cells_count,
        "message": f"Успешно заполнено {updated_cells_count} ячеек на основании документов."
    }
class CommentUpdate(BaseModel):
    comment: Optional[str] = None

@router.put("/{tabel_id}/comment")
def update_tabel_comment(
    tabel_id: int,
    payload: CommentUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    """Обновить комментарий к табелю (автосохранение)."""
    tabel = _get_tabel_or_404(tabel_id, db)
    _check_write_access(tabel, user, db)
    tabel.comment = payload.comment
    db.commit()
    return {"ok": True, "comment": tabel.comment}