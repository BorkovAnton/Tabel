SP = 'frontend/src/views/Settings.vue'
with open(SP, 'r', encoding='utf-8') as f:
    c = f.read()
ok = []

# 1. form — после print_zebra_color
if "print_width_fio_coef: 9," not in c:
    c = c.replace("  print_zebra_color: '#a3a1a1',",
                  "  print_zebra_color: '#a3a1a1',\n  print_width_fio_coef: 9,")
    ok.append("✅ form: print_width_fio_coef")

# 2. load (3 места) — после print_zebra_color
c = c.replace("form.print_zebra_color = data.print_zebra_color || '#a3a1a1'",
              "form.print_zebra_color = data.print_zebra_color || '#a3a1a1'\n    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)")
ok.append("✅ load: print_width_fio_coef (3 места)")

# 3. dirty-check — после проверки zebra_color
c = c.replace("form.print_zebra_color !== (original.value.print_zebra_color ?? '#a3a1a1')",
              "form.print_zebra_color !== (original.value.print_zebra_color ?? '#a3a1a1') || Number(form.print_width_fio_coef) !== Number(original.value.print_width_fio_coef ?? 9)")
ok.append("✅ dirty-check: print_width_fio_coef")

# 4. save payload (2 места) — после print_zebra_color
c = c.replace("      print_zebra_color: form.print_zebra_color || '#a3a1a1',",
              "      print_zebra_color: form.print_zebra_color || '#a3a1a1',\n      print_width_fio_coef: Number(form.print_width_fio_coef) || 9,")
ok.append("✅ save payload: print_width_fio_coef")

# 5. Поле ввода в шаблон — после color picker зебры
picker = ('\n            <v-text-field\n'
          '              v-model.number="form.print_width_fio_coef"\n'
          '              label="Коэффициент ширины колонки ФИО"\n'
          '              type="number"\n'
          '              step="0.1"\n'
          '              min="1"\n'
          '              max="30"\n'
          '              density="compact"\n'
          '              variant="outlined"\n'
          '              hide-details\n'
          '              class="mt-2"\n'
          '              style="max-width: 200px;"\n'
          '              hint="Умножается на размер шрифта ФИО (по умолчанию 9)"\n'
          '              persistent-hint\n'
          '            />')
if 'v-model.number="form.print_width_fio_coef"' not in c:
    # Вставляем после color picker зебры (ищем его закрывающий </div>)
    anchor_html = '              <span class="text-caption text-grey">{{ form.print_zebra_color }}</span>\n            </div>'
    if anchor_html in c:
        c = c.replace(anchor_html, anchor_html + picker)
        ok.append("✅ шаблон: поле ввода коэффициента ФИО")
    else:
        ok.append("⚠️ шаблон: не нашёл якорь для вставки поля")

with open(SP, 'w', encoding='utf-8') as f:
    f.write(c)
for o in ok: print(o)