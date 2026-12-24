TP = 'frontend/src/views/TabelPrint.vue'
with open(TP, 'r', encoding='utf-8') as f:
    c = f.read()
ok = []

# 1. Добавить width_fio_coef в начальное значение printSettings (после coef_summary)
old_init = "  coef_summary: {},"
new_init = "  coef_summary: {},\n  width_fio_coef: 9,"
if old_init in c and 'width_fio_coef' not in c[:c.find('const printSettings') + 500]:
    c = c.replace(old_init, new_init, 1)
    ok.append("✅ printSettings init: width_fio_coef")

# 2. Добавить width_fio_coef в загрузку из data (после zebra_color)
old_load = "      zebra_color: data.print_zebra_color || '#a3a1a1',"
new_load = "      zebra_color: data.print_zebra_color || '#a3a1a1',\n      width_fio_coef: Number(data.print_width_fio_coef ?? 9),"
if old_load in c and 'width_fio_coef' not in c[c.find('printSettings.value = {'):]:
    c = c.replace(old_load, new_load)
    ok.append("✅ printSettings load: width_fio_coef")

# 3. Заменить * 9 на * printSettings.width_fio_coef в строке 24
old_col = "width: printSettings.font_fio * 9 + 'px'"
new_col = "width: printSettings.font_fio * printSettings.width_fio_coef + 'px'"
if old_col in c:
    c = c.replace(old_col, new_col)
    ok.append("✅ <col> ширина: 9 → width_fio_coef")
else:
    ok.append("⚠️ <col>: якорь не найден")

# 4. Убрать !important из .col-fio (строки 1095-1097)
old_css = """.col-fio {
    width: auto !important;
    min-width: 100px !important;
    max-width: 154px !important;
  }"""
new_css = """.col-fio {
    width: auto;
    min-width: 100px;
    max-width: 154px;
  }"""
if old_css in c:
    c = c.replace(old_css, new_css)
    ok.append("✅ .col-fio: убраны !important")
else:
    ok.append("⚠️ .col-fio: якорь не найден")

with open(TP, 'w', encoding='utf-8') as f:
    f.write(c)
for o in ok: print(o)