import re

TP = 'frontend/src/views/TabelPrint.vue'
with open(TP, 'rb') as f:
    raw = f.read()

EOL = '\r\n' if b'\r\n' in raw else '\n'
c = raw.decode('utf-8')

ok = []
changes = []

# === 1. :style на <table> — добавляем три CSS-переменные ===
old_table = '<table class="t13-table" :style="{ \'--zebra-color\': printSettings.zebra_color }">'
new_table = '<table class="t13-table" :style="{ \'--zebra-color\': printSettings.zebra_color, \'--fio-font\': printSettings.font_fio + \'px\', \'--table-font\': printSettings.font_table + \'px\', \'--summary-font\': printSettings.font_summary + \'px\' }">'

if old_table in c:
    c = c.replace(old_table, new_table)
    ok.append("✅ <table>: добавлены CSS-переменные --fio-font, --table-font, --summary-font")
    changes.append(f"- {old_table}")
    changes.append(f"+ {new_table}")
else:
    ok.append("⚠️ <table>: якорь не найден")

# === 2. Замена 17px на var(--fio-font) в .col-fio ===
# Строки 811, 830
old_fio1 = '  font-size: 17px !important;  /* Увеличенный шрифт */'
new_fio1 = '  font-size: var(--fio-font, 17px) !important;  /* Увеличенный шрифт */'

count = c.count(old_fio1)
if count > 0:
    c = c.replace(old_fio1, new_fio1)
    ok.append(f"✅ .col-fio: заменено {count} вхождений 17px → var(--fio-font)")
    changes.append(f"- {old_fio1}")
    changes.append(f"+ {new_fio1}")

# === 3. Замена 15px на var(--table-font) в .col-day-cell и .day-hours-only ===
old_table_font = '  font-size: 15px !important;'
new_table_font = '  font-size: var(--table-font, 15px) !important;'

count = c.count(old_table_font)
if count > 0:
    c = c.replace(old_table_font, new_table_font)
    ok.append(f"✅ .col-day-cell/.day-hours-only: заменено {count} вхождений 15px → var(--table-font)")
    changes.append(f"- {old_table_font}")
    changes.append(f"+ {new_table_font}")

# === 4. Замена 12px на var(--summary-font) в .col-summary-header ===
old_summary = '  font-size: 12px !important;  /* Увеличенный шрифт */'
new_summary = '  font-size: var(--summary-font, 12px) !important;  /* Увеличенный шрифт */'

if old_summary in c:
    c = c.replace(old_summary, new_summary)
    ok.append("✅ .col-summary-header: заменено 12px → var(--summary-font)")
    changes.append(f"- {old_summary}")
    changes.append(f"+ {new_summary}")

# === 5. Замена 12px в .col-total-label ===
old_total = '  font-size: 12px;'
new_total = '  font-size: var(--summary-font, 12px);'

if old_total in c:
    c = c.replace(old_total, new_total, 1)  # только первое вхождение
    ok.append("✅ .col-total-label: заменено 12px → var(--summary-font)")
    changes.append(f"- {old_total}")
    changes.append(f"+ {new_total}")

# === 6. @media print — замена 17px и 12px ===
old_print_17 = '    font-size: 17px !important;  /* ЕДИНЫЙ РАЗМЕР при печати */'
new_print_17 = '    font-size: var(--fio-font, 17px) !important;  /* ЕДИНЫЙ РАЗМЕР при печати */'

if old_print_17 in c:
    c = c.replace(old_print_17, new_print_17)
    ok.append("✅ @media print: заменено 17px → var(--fio-font)")

old_print_12 = '    font-size: 12px !important;'
new_print_12 = '    font-size: var(--summary-font, 12px) !important;'

if old_print_12 in c:
    c = c.replace(old_print_12, new_print_12)
    ok.append("✅ @media print: заменено 12px → var(--summary-font)")

# Записываем
with open(TP, 'wb') as f:
    f.write(c.encode('utf-8'))

print("ИЗМЕНЕНИЯ В TabelPrint.vue:")
for o in ok:
    print(" ", o)

print("\n=== DIFF ===")
for ch in changes:
    print(ch)