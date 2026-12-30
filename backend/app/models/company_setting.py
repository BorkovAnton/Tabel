from sqlalchemy import ForeignKey, Integer, String, JSON, Float, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class CompanySetting(Base):
    """Настройки предприятия: название и руководитель.

    Используется в печатных формах табелей, отчетах Excel и шапках документов.
    Хранится одна запись (id=1).
    """
    __tablename__ = "company_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")
    director_position: Mapped[str] = mapped_column(String(100), nullable=False, default="Генеральный директор")
    director_name: Mapped[str] = mapped_column(String(255), nullable=False, default="")

    # Порог переработки в минутах (общий для всех графиков).
    # Превышение нормы <= порога не считается сверхурочным. 0 = считать любую переработку.
    overtime_threshold: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # ─── Настройки печати табелей ───
    print_font_fio: Mapped[int] = mapped_column(Integer, nullable=False, default=17)
    print_font_table: Mapped[int] = mapped_column(Integer, nullable=False, default=13)
    print_font_summary: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    print_width_summary_base: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    # Коэффициенты ширины итоговых колонок: {"total_hours": 1.77, "fact_days": 1.0, ...}
    # NULL = использовать дефолты. Тип JSON (Postgres сам мапит в JSONB)
    print_coef_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)
    # Цвет фона чётных строк (зебра) в печатной форме Т-13
    print_zebra_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#a3a1a1")
    # Коэффициент ширины колонки ФИО в печатной форме (умножается на размер шрифта)
    print_width_fio_coef: Mapped[float] = mapped_column(Float, nullable=False, default=9.0)
    # Коэффициент высоты строк сотрудников в печатной форме (шапка и ИТОГО не меняются)
    print_row_height_coef: Mapped[float] = mapped_column(Float, nullable=False, default=1.0)
    # Включить/выключить зебру (чётные строки)
    print_zebra_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Цвет подсветки выходных дней
    print_weekend_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#f0f0f0")
    # Включить/выключить подсветку выходных
    print_weekend_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    # ─── Роли согласования табеля ───
    # Начальник отдела кадров: проверяет табель после создателя.
    hr_manager_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    # Специалист службы безопасности: финальная проверка после кадровика.
    security_specialist_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)

    hr_manager: Mapped["User | None"] = relationship("User", foreign_keys=[hr_manager_id])
    security_specialist: Mapped["User | None"] = relationship("User", foreign_keys=[security_specialist_id])
