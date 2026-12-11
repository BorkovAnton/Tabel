with open('frontend/src/views/Settings.vue', 'r', encoding='utf-8') as f:
    content = f.read()

# === 1. Проверяем импорт summaryColumns ===
if 'import { summaryColumns }' not in content:
    # Добавляем импорт после других импортов
    old_import = "import { auth } from '../auth'"
    new_import = """import { auth } from '../auth'
import { summaryColumns } from '../utils/tabelCalculations'

// Коэффициенты по умолчанию
const DEFAULT_COEFS = {
  total_hours: 1.77,
  overtime_total: 1.2,
  overtime_hours: 1.2,
  night_hours: 1.0,
  tariff_hours: 1.0,
  fact_days: 1.0,
  vacation: 1.0,
  sick: 1.0,
  admin_leave: 1.0,
  weekend_holiday: 1.0,
  other_absence: 1.0,
  overtime_days: 1.0,
  kdu_work_days: 1.0,
  kdu_weekend_days: 1.0,
}

function getDefaultCoef(key) {
  return DEFAULT_COEFS[key] ?? 1.0
}"""
    
    if old_import in content:
        content = content.replace(old_import, new_import)
        print("✅ Импорт summaryColumns добавлен")
    else:
        print("⚠️ Не нашёл место для импорта")

# === 2. Обёртываем карточку в v-form с кнопкой сохранения ===
# Находим карточку "Настройки печати табелей"
import re

# Ищем начало карточки
card_start = content.find('<!-- Настройки печати табелей -->')
if card_start != -1:
    # Находим конец карточки (следующий </v-card>)
    card_end = content.find('</v-card>', card_start) + len('</v-card>')
    
    if card_end > card_start:
        card_content = content[card_start:card_end]
        
        # Проверяем, есть ли уже v-form
        if '<v-form' not in card_content:
            # Обёртываем в v-form
            new_card = '''<v-form @submit.prevent="savePrintSettings">
          <!-- Настройки печати табелей -->
          <v-card class="pa-4 mt-4" elevation="2">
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

            <div class="mt-4">
              <v-btn
                color="primary"
                variant="flat"
                prepend-icon="mdi-content-save"
                :loading="saving"
                :disabled="!auth.isAdmin || loading"
                @click="savePrintSettings"
              >
                Сохранить настройки печати
              </v-btn>
            </div>
          </v-card>
        </v-form>'''
            
            content = content[:card_start] + new_card + content[card_end:]
            print("✅ Карточка обёрнута в v-form с кнопкой сохранения")
        else:
            print("ℹ️ Карточка уже в v-form")
    else:
        print("⚠️ Не нашёл конец карточки")
else:
    print("❌ Карточка не найдена")

# === 3. Добавляем функцию savePrintSettings ===
if 'function savePrintSettings' not in content:
    # Находим место перед onMounted
    old_onmounted = '''onMounted(() => {
  load()
  loadUsers()
})'''
    
    new_function = '''async function savePrintSettings() {
  saving.value = true
  error.value = ''
  try {
    const { data } = await api.put('/company-settings/', {
      company_name: form.company_name,
      director_position: form.director_position,
      director_name: form.director_name,
      overtime_threshold: Number(form.overtime_threshold) || 0,
      hr_manager_id: form.hr_manager_id ?? null,
      security_specialist_id: form.security_specialist_id ?? null,
      print_font_fio: Number(form.print_font_fio) || 17,
      print_font_table: Number(form.print_font_table) || 13,
      print_font_summary: Number(form.print_font_summary) || 12,
      print_width_summary_base: Number(form.print_width_summary_base) || 35,
      print_coef_summary: form.print_coef_summary || {},
    })
    form.print_font_fio = Number(data.print_font_fio ?? 17)
    form.print_font_table = Number(data.print_font_table ?? 13)
    form.print_font_summary = Number(data.print_font_summary ?? 12)
    form.print_width_summary_base = Number(data.print_width_summary_base ?? 35)
    form.print_coef_summary = data.print_coef_summary || {}
    original.value = { ...data }
    saved.value = true
  } catch (e) {
    error.value = e.response?.data?.detail || 'Не удалось сохранить настройки печати'
  } finally {
    saving.value = false
  }
}

onMounted(() => {
  load()
  loadUsers()
})'''
    
    if old_onmounted in content:
        content = content.replace(old_onmounted, new_function)
        print("✅ Функция savePrintSettings добавлена")
    else:
        print("⚠️ Не нашёл onMounted")

with open('frontend/src/views/Settings.vue', 'w', encoding='utf-8') as f:
    f.write(content)

print("\n🎉 Готово! Обнови страницу (Ctrl+Shift+R).")