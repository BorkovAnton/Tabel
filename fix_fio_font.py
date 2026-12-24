TP = 'frontend/src/views/TabelPrint.vue'
with open(TP, 'r', encoding='utf-8') as f:
    c = f.read()

ok = []

# Заменяем 17px в .col-fio (с разным количеством пробелов)
old_fio = '  font-size: 17px !important;      /* Увеличенный шрифт */'
new_fio = '  font-size: var(--fio-font, 17px) !important;      /* Увеличенный шрифт */'

if old_fio in c:
    c = c.replace(old_fio, new_fio)
    ok.append("✅ .col-fio: заменено 17px → var(--fio-font)")
else:
    ok.append("⚠️ .col-fio: якорь не найден — проверь пробелы")

# Также заменим в .col-days-header (заголовок "Числа месяца")
old_days = '  font-size: 17px;             /* Увеличенный шрифт */'
new_days = '  font-size: var(--fio-font, 17px);             /* Увеличенный шрифт */'

if old_days in c:
    c = c.replace(old_days, new_days)
    ok.append("✅ .col-days-header: заменено 17px → var(--fio-font)")

with open(TP, 'w', encoding='utf-8') as f:
    f.write(c)

for o in ok:
    print(o)