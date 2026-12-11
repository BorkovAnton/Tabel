with open('frontend/src/views/Settings.vue', 'r', encoding='utf-8') as f:
    content = f.read()

# Находим карточку "Настройки печати табелей"
import re

# Ищем карточку от начала до конца
match = re.search(r'(<!-- Настройки печати табелей -->\s*<v-card class="pa-4 mt-4"[^>]*>.*?</v-card>)', content, re.DOTALL)

if match:
    card = match.group(1)
    print(f"✅ Нашёл карточку ({len(card)} символов)")
    
    # Вырезаем карточку из текущего места
    content_without_card = content[:match.start()] + content[match.end():]
    
    # Находим закрывающий </v-row> после карточки
    # Карточка была внутри v-col, который закрывается на строке 294
    # v-row закрывается на строке 295
    
    # Ищем последний </v-row> в файле
    last_vrow = content_without_card.rfind('</v-row>')
    
    if last_vrow != -1:
        print(f"✅ Нашёл </v-row> на позиции {last_vrow}")
        
        # Новая карточка на всю ширину (после </v-row>)
        new_card = '''

  <v-row>
    <v-col cols="12">
      <!-- Настройки печати табелей -->
      <v-card class="pa-4" elevation="2">
        <v-card-title class="px-0 pt-0">Настройки печати табелей</v-card-title>
        <v-card-subtitle class="px-0 pb-3">
          Размеры шрифтов и ширины колонок в печатной форме Т-13.
          Дни месяца распределяются автоматически на оставшееся место.
        </v-card-subtitle>

        <v-divider class="my-4" />
        <div class="text-subtitle-1 font-weight-medium mb-3">Размеры шрифтов (px)</div>

        <v-row>
          <v-col cols="12" md="4">
            <v-text-field
              v-model.number="form.print_font_fio"
              label="Размер шрифта ФИО"
              type="number"
              min="10"
              max="24"
              variant="outlined"
              density="comfortable"
              :disabled="!auth.isAdmin || loading"
              hint="Текущее значение: 17px"
              persistent-hint
            />
          </v-col>
          <v-col cols="12" md="4">
            <v-text-field
              v-model.number="form.print_font_table"
              label="Размер шрифта табличной части"
              type="number"
              min="8"
              max="20"
              variant="outlined"
              density="comfortable"
              :disabled="!auth.isAdmin || loading"
              hint="Текущее значение: 13px"
              persistent-hint
            />
          </v-col>
          <v-col cols="12" md="4">
            <v-text-field
              v-model.number="form.print_font_summary"
              label="Размер шрифта итогов"
              type="number"
              min="8"
              max="20"
              variant="outlined"
              density="comfortable"
              :disabled="!auth.isAdmin || loading"
              hint="Текущее значение: 12px"
              persistent-hint
            />
          </v-col>
        </v-row>

        <v-divider class="my-4" />
        <div class="text-subtitle-1 font-weight-medium mb-3">Ширина итоговых колонок</div>

        <v-row>
          <v-col cols="12" md="6">
            <v-text-field
              v-model.number="form.print_width_summary_base"
              label="Базовая ширина итоговой ячейки (px)"
              type="number"
              min="20"
              max="80"
              variant="outlined"
              density="comfortable"
              :disabled="!auth.isAdmin || loading"
              hint="Остальные колонки = база × коэффициент"
              persistent-hint
            />
          </v-col>
        </v-row>

        <div class="text-subtitle-2 font-weight-medium mt-4 mb-2">Коэффициенты для каждой итоговой колонки</div>
        <v-alert type="info" variant="tonal" density="compact" class="mb-4">
          Ширина колонки = базовая ширина × коэффициент. Например: база 35px × 1.8 = 63px.
        </v-alert>

        <v-row>
          <v-col
            v-for="col in summaryColumns"
            :key="col.key"
            cols="12"
            md="3"
          >
            <v-text-field
              v-model.number="form.print_coef_summary[col.key]"
              :label="col.label"
              type="number"
              min="0.3"
              max="3"
              step="0.1"
              variant="outlined"
              density="compact"
              :disabled="!auth.isAdmin || loading"
              :hint="`По умолчанию: ${getDefaultCoef(col.key)}`"
              persistent-hint
            />
          </v-col>
        </v-row>
      </v-card>
    </v-col>
  </v-row>'''
        
        # Вставляем карточку после </v-row>
        content_fixed = content_without_card[:last_vrow + len('</v-row>')] + new_card + content_without_card[last_vrow + len('</v-row>'):]
        
        with open('frontend/src/views/Settings.vue', 'w', encoding='utf-8') as f:
            f.write(content_fixed)
        
        print("✅ Карточка вынесена на всю ширину страницы")
    else:
        print("⚠️ Не нашёл </v-row>")
else:
    print("❌ Карточка не найдена")