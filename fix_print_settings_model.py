# === 1. Модель: правильное JSON-поле ===
with open('backend/app/models/company_setting.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Правильный импорт JSON
if 'from sqlalchemy import ForeignKey, Integer, String' in content:
    content = content.replace(
        'from sqlalchemy import ForeignKey, Integer, String',
        'from sqlalchemy import ForeignKey, Integer, String, JSON'
    )
    print("✅ Импорт: добавлен JSON")

# Добавляем поля ПЕРЕД блоком ролей согласования
old_hr = '    # ─── Роли согласования табеля ───'
new_fields = '''    # ─── Настройки печати табелей ───
    print_font_fio: Mapped[int] = mapped_column(Integer, nullable=False, default=17)
    print_font_table: Mapped[int] = mapped_column(Integer, nullable=False, default=13)
    print_font_summary: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    print_width_summary_base: Mapped[int] = mapped_column(Integer, nullable=False, default=35)
    # Коэффициенты ширины итоговых колонок: {"total_hours": 1.77, "fact_days": 1.0, ...}
    # NULL = использовать дефолты. Тип JSON (Postgres сам мапит в JSONB)
    print_coef_summary: Mapped[dict | None] = mapped_column(JSON, nullable=True, default=None)

    # ─── Роли согласования табеля ───'''

if old_hr in content:
    content = content.replace(old_hr, new_fields, 1)
    print("✅ Модель: поля добавлены с правильным JSON-типом")
else:
    print("⚠️ Модель: не нашёл блок ролей согласования")

with open('backend/app/models/company_setting.py', 'w', encoding='utf-8') as f:
    f.write(content)

# === 2. API: схемы (то же, что и раньше — оно было корректно) ===
with open('backend/app/api/company_settings.py', 'r', encoding='utf-8') as f:
    content = f.read()

old_base_end = '    security_specialist_id: Optional[int] = None'
new_base_end = '''    security_specialist_id: Optional[int] = None
    # Настройки печати табелей
    print_font_fio: int = 17
    print_font_table: int = 13
    print_font_summary: int = 12
    print_width_summary_base: int = 35
    print_coef_summary: Optional[dict] = None'''

if old_base_end in content and 'print_font_fio' not in content:
    content = content.replace(old_base_end, new_base_end, 1)
    print("✅ API: схема расширена")
elif 'print_font_fio' in content:
    print("ℹ️ API: схема уже расширена")
else:
    print("⚠️ API: не нашёл место в схеме")

old_update = '''    settings.hr_manager_id = payload.hr_manager_id
    settings.security_specialist_id = payload.security_specialist_id
    db.commit()'''

new_update = '''    settings.hr_manager_id = payload.hr_manager_id
    settings.security_specialist_id = payload.security_specialist_id
    # Настройки печати
    settings.print_font_fio = payload.print_font_fio
    settings.print_font_table = payload.print_font_table
    settings.print_font_summary = payload.print_font_summary
    settings.print_width_summary_base = payload.print_width_summary_base
    settings.print_coef_summary = payload.print_coef_summary
    db.commit()'''

if old_update in content:
    content = content.replace(old_update, new_update)
    print("✅ API: update расширен")
else:
    print("⚠️ API: не нашёл блок update")

with open('backend/app/api/company_settings.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("\n🎉 Готово. Перезапусти бэкенд: docker compose restart backend")