TP = 'frontend/src/views/TabelPrint.vue'
with open(TP, 'r', encoding='utf-8') as f:
    c = f.read()
ok = []

# 1. printSettings — добавить width_fio_coef после zebra_color
old_ps = "zebra_color: data.print_zebra_color || '#a3a1a1',"
new_ps = "zebra_color: data.print_zebra_color || '#a3a1a1',\n      width_fio_coef: Number(data.print_width_fio_coef ?? 9),"
if old_ps in c and 'width_fio_coef' not in c:
    c = c.replace(old_ps, new_ps)
    ok.append("✅ printSettings: width_fio_coef")

# 2. Замена хардкода * 9 на * printSettings.width_fio_coef
# Строка 24: <col :style="{ width: printSettings.font_fio * 9 + 'px' }" />
old_col = "width: printSettings.font_fio * 9 + 'px'"
new_col = "width: printSettings.font_fio * printSettings.width_fio_coef + 'px'"
if old_col in c:
    c = c.replace(old_col, new_col)
    ok.append("✅ Колонка ФИО: 9 → printSettings.width_fio_coef")
else:
    ok.append("⚠️ Колонка ФИО: якорь не найден")

with open(TP, 'w', encoding='utf-8') as f:
    f.write(c)
for o in ok: print(o)