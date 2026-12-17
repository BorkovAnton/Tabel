with open('backend/app/api/employees.py', 'r', encoding='utf-8') as f:
    content = f.read()

ok = []

# === 1. Добавляем параметр department_id ===
old_params = '''def get_employees(
    skip: int = 0,
    limit: int = 3000,
    search: Optional[str] = Query(None, description="Поиск по ФИО / таб. номеру / подразделению"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):'''

new_params = '''def get_employees(
    skip: int = 0,
    limit: int = 3000,
    department_id: Optional[int] = Query(None, description="Фильтр по подразделению"),
    search: Optional[str] = Query(None, description="Поиск по ФИО / таб. номеру / подразделению"),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):'''

if old_params in content:
    content = content.replace(old_params, new_params)
    ok.append("✅ Добавлен параметр department_id")
else:
    ok.append("⚠️ Не нашёл точный блок параметров — проверь вручную")

# === 2. Добавляем фильтрацию ПОСЛЕ query = db.query(Employee) ===
old_query = '''    query = db.query(Employee)

    # Ограничение по доступным подразделениям (для пользователей без полного доступа)'''

new_query = '''    query = db.query(Employee)

    # Фильтрация по конкретному подразделению (если передан department_id)
    if department_id is not None:
        query = query.filter(Employee.department_id == department_id)

    # Ограничение по доступным подразделениям (для пользователей без полного доступа)'''

if old_query in content:
    content = content.replace(old_query, new_query)
    ok.append("✅ Добавлена фильтрация по department_id")
else:
    ok.append("⚠️ Не нашёл место для фильтрации — проверь вручную")

with open('backend/app/api/employees.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("ИЗМЕНЕНИЯ:")
for o in ok:
    print(" ", o)