import py_compile
ok = []

# === 1. Модель ===
MP = 'backend/app/models/company_setting.py'
with open(MP, 'r', encoding='utf-8') as f:
    m = f.read()

anchor = '    print_zebra_color: Mapped[str] = mapped_column(String(20), nullable=False, default="#a3a1a1")'
new_field = anchor + '\n    # Коэффициент ширины колонки ФИО в печатной форме (умножается на размер шрифта)\n    print_width_fio_coef: Mapped[float] = mapped_column(Float, nullable=False, default=9.0)'

if anchor in m and 'print_width_fio_coef' not in m:
    m = m.replace(anchor, new_field)
    with open(MP, 'w', encoding='utf-8') as f:
        f.write(m)
    py_compile.compile(MP, doraise=True)
    ok.append("✅ Модель: print_width_fio_coef")
else:
    ok.append("⚠️ Модель: якорь не найден или поле уже есть")

# === 2. Схема Base + update setattr ===
AP = 'backend/app/api/company_settings.py'
with open(AP, 'r', encoding='utf-8') as f:
    c = f.read()

# 2a. Base — после print_zebra_color
anchor_b = '    print_zebra_color: str = "#a3a1a1"'
new_b = anchor_b + '\n    print_width_fio_coef: float = 9.0'
if anchor_b in c and 'print_width_fio_coef' not in c:
    c = c.replace(anchor_b, new_b)
    ok.append("✅ Base: print_width_fio_coef")

# 2b. update — после print_zebra_color
anchor_u = '    settings.print_zebra_color = payload.print_zebra_color'
new_u = anchor_u + '\n    settings.print_width_fio_coef = payload.print_width_fio_coef'
if anchor_u in c and 'settings.print_width_fio_coef' not in c:
    c = c.replace(anchor_u, new_u)
    ok.append("✅ update: setattr print_width_fio_coef")

with open(AP, 'w', encoding='utf-8') as f:
    f.write(c)
try:
    py_compile.compile(AP, doraise=True)
    ok.append("✅ API: синтаксис OK")
except py_compile.PyCompileError as e:
    ok.append(f"❌ API: {e}")

for o in ok: print(o)