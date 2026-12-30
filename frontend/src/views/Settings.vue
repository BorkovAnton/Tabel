<template>
  <div>
    <h2 class="mb-4">Настройки</h2>

    <v-row>
      <v-col cols="12" md="6">
        <v-card class="pa-4" elevation="2">
          <v-card-title class="px-0 pt-0">Реквизиты предприятия</v-card-title>
          <v-card-subtitle class="px-0 pb-3">
            Используются в печатных формах табелей, отчётах Excel и шапках документов.
          </v-card-subtitle>

          <v-alert v-if="error" type="error" class="mb-4" density="compact" closable>{{ error }}</v-alert>
          <v-alert v-if="saved" type="success" class="mb-4" density="compact" closable>
            Настройки сохранены
          </v-alert>

          <v-form @submit.prevent="save">
            <v-text-field
              v-model="form.company_name"
              label="Название предприятия"
              variant="outlined"
              density="comfortable"
              class="mb-4"
              :loading="loading"
              :disabled="!auth.isAdmin"
              :rules="[v => !!String(v || '').trim() || 'Обязательное поле']"
              persistent-hint
              hint="Например: ООО «СтройИнвест»"
            />

            <v-text-field
              v-model="form.director_position"
              label="Должность руководителя"
              variant="outlined"
              density="comfortable"
              class="mb-4"
              :disabled="!auth.isAdmin"
              hint="Например: Генеральный директор"
            />

            <v-text-field
              v-model="form.director_name"
              label="ФИО руководителя"
              variant="outlined"
              density="comfortable"
              class="mb-4"
              :rules="[v => !!String(v || '').trim() || 'Обязательное поле']"
              :disabled="!auth.isAdmin"
              hint="Например: Иванов Иван Иванович"
            />

            <!-- Настройки расчёта -->
            <v-divider class="my-4" />
            <div class="text-subtitle-1 font-weight-medium mb-2">Настройки расчёта</div>
            <v-alert type="info" variant="tonal" density="compact" class="mb-4">
              Применяются ко всем графикам работы при расчёте сверхурочных часов
              в фактическом табеле и отчётах.
            </v-alert>

            <v-text-field
              v-model.number="form.overtime_threshold"
              label="Порог переработки (минут)"
              type="number"
              min="0"
              step="5"
              variant="outlined"
              density="comfortable"
              class="mb-4"
              :disabled="!auth.isAdmin"
              prepend-inner-icon="mdi-timer-outline"
              hint="Превышение нормы менее или равное этому значению не считается сверхурочным. 0 = считать любую переработку."
              persistent-hint
            />

            <v-alert type="info" variant="tonal" density="compact" class="mb-4 mt-6">
              <strong>Пример:</strong> если порог = 30 мин, то:<br>
              • переработка 15 мин → сверхурочные = 0<br>
              • переработка 36 мин → сверхурочные = 36 мин
            </v-alert>

            <div class="mt-4">
              <v-btn
                color="primary"
                variant="flat"
                prepend-icon="mdi-content-save"
                :loading="saving"
                :disabled="!auth.isAdmin || loading"
                @click="save"
              >
                Сохранить
              </v-btn>
              <v-btn
                v-if="!saving && isDirty"
                variant="text"
                class="ml-2"
                prepend-icon="mdi-restore"
                @click="load"
              >
                Сбросить изменения
              </v-btn>
            </div>

            <v-alert v-if="!auth.isAdmin" type="info" class="mt-4" density="compact">
              Просмотр настроек доступен всем, изменять их может только Администратор.
            </v-alert>
          </v-form>
        </v-card>
      </v-col>

      <v-col cols="12" md="6">
        <!-- Роли и согласование табеля -->
        <v-card class="pa-4 mb-4" elevation="2">
          <v-card-title class="px-0 pt-0">Роли и согласование табеля</v-card-title>
          <v-card-subtitle class="px-0 pb-3">
            Эти пользователи смогут проверять табели. После проверки табель блокируется для редактирования создателем.
          </v-card-subtitle>

          <v-row>
            <v-col cols="12">
              <v-autocomplete
                v-model="form.hr_manager_id"
                :items="users"
                item-title="full_name_display"
                item-value="id"
                label="Начальник отдела кадров"
                variant="outlined"
                density="comfortable"
                clearable
                class="mb-4"
                :disabled="!auth.isAdmin || loading"
                prepend-inner-icon="mdi-account-tie"
                placeholder="Выберите пользователя..."
                hint="Может проверять табели после создателя"
                persistent-hint
              >
                <template #item="{ props, item }">
                  <v-list-item v-bind="props" :subtitle="item.raw.username" prepend-icon="mdi-account-tie" />
                </template>
              </v-autocomplete>
            </v-col>

            <v-col cols="12">
              <v-autocomplete
                v-model="form.security_specialist_id"
                :items="users"
                item-title="full_name_display"
                item-value="id"
                label="Специалист службы безопасности"
                variant="outlined"
                density="comfortable"
                clearable
                :disabled="!auth.isAdmin || loading"
                prepend-inner-icon="mdi-shield-account"
                placeholder="Выберите пользователя..."
                hint="Проверяет табель после начальника отдела кадров"
                persistent-hint
              >
                <template #item="{ props, item }">
                  <v-list-item v-bind="props" :subtitle="item.raw.username" prepend-icon="mdi-shield-account" />
                </template>
              </v-autocomplete>
            </v-col>
          </v-row>

          <v-alert type="info" variant="tonal" density="compact" class="mt-4">
            Порядок согласования: создатель заполняет табель → начальник отдела кадров
            ставит «Проверено» (создатель теряет право редактировать) → специалист СБ
            ставит «Проверено» (табель полностью блокируется). Повторная установка галочки
            снимает проверку.
          </v-alert>
        </v-card>

        <v-card class="pa-4" elevation="2">
          <v-card-title class="px-0 pt-0">Предпросмотр в документах</v-card-title>
          <v-card-subtitle class="px-0 pb-3">
            Так данные будут выглядеть в шапке табеля / отчёта:
          </v-card-subtitle>

          <div class="doc-preview mt-2">
            <div class="text-h6 text-center">{{ form.company_name || 'Название предприятия' }}</div>
            <div class="text-center mt-4">{{ form.director_position || 'Генеральный директор' }}</div>
            <div class="text-center font-weight-medium">{{ form.director_name || 'ФИО руководителя' }}</div>
            <div class="text-caption d-block text-center mt-4 grey--text">
              «Утверждаю» — подпись руководителя на печатной форме табеля
            </div>
          </div>
        </v-card>

        
      </v-col>
    </v-row>

  <v-row>
    <v-col cols="12">
      <v-form @submit.prevent="savePrintSettings">
          <!-- Настройки печати табелей -->
          <v-card class="pa-4 mt-4" elevation="2">
            <v-card-title class="px-0 pt-0">Настройки печати табелей</v-card-title>
            <div class="d-flex align-center mb-3" style="gap:12px;">
              <span class="text-body-2">Цвет зебры (чётные строки):</span>
              <input type="color" v-model="form.print_zebra_color" style="width:48px;height:32px;border:none;cursor:pointer;background:none;" />
              <span class="text-caption text-grey">{{ form.print_zebra_color }}</span>
            </div>
            <v-checkbox
              v-model="form.print_zebra_enabled"
              label="Включить зебру (чётные строки)"
              density="compact"
              hide-details
              class="mt-2"
            />
            <div class="d-flex align-center mb-3" style="gap:12px;">
              <span class="text-body-2">Цвет выходных:</span>
              <input type="color" v-model="form.print_weekend_color" style="width:48px;height:32px;border:none;cursor:pointer;background:none;" />
              <span class="text-caption text-grey">{{ form.print_weekend_color }}</span>
            </div>
            <v-checkbox
              v-model="form.print_weekend_enabled"
              label="Включить подсветку выходных"
              density="compact"
              hide-details
            />
            <v-text-field
              v-model.number="form.print_width_fio_coef"
              label="Коэффициент ширины колонки ФИО"
              type="number"
              step="0.1"
              min="1"
              max="30"
              density="compact"
              variant="outlined"
              hide-details
              class="mt-2"
              style="max-width: 200px;"
              hint="Умножается на размер шрифта ФИО (по умолчанию 9)"
              persistent-hint
            />
            <v-text-field
              v-model.number="form.print_row_height_coef"
              label="Коэффициент высоты строк сотрудников"
              type="number"
              step="0.1"
              min="0.5"
              max="3"
              density="compact"
              variant="outlined"
              hide-details
              class="mt-2"
              style="max-width: 200px;"
              hint="1.0 = стандартная высота (20px), 1.5 = в полтора раза выше"
              persistent-hint
            />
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
        </v-form>
    </v-col>
  </v-row>
  </div>
</template>

<script setup>
import { onMounted, reactive, ref, computed } from 'vue'
import api from '../api'
import { auth } from '../auth'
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
}

const loading = ref(false)
const saving = ref(false)
const saved = ref(false)
const error = ref('')
const original = ref(null)

const form = reactive({
  company_name: '',
  director_position: 'Генеральный директор',
  director_name: '',
  overtime_threshold: 0,
  hr_manager_id: null,
  security_specialist_id: null,
  // Настройки печати табелей
  print_font_fio: 17,
  print_font_table: 13,
  print_font_summary: 12,
  print_width_summary_base: 35,
  print_coef_summary: {},
  print_zebra_color: '#a3a1a1',
  print_width_fio_coef: 9,
  print_row_height_coef: 1,
  print_zebra_enabled: true,
  print_weekend_color: '#f0f0f0',
  print_weekend_enabled: true,
})

// Пользователи для выбора ролей согласования (список доступен всем авторизованным)
const users = ref([])

async function loadUsers() {
  try {
    const { data } = await api.get('/auth/users')
    users.value = (data || []).map(u => ({
      id: u.id,
      username: u.username,
      full_name_display: u.full_name ? `${u.full_name} (${u.username})` : u.username,
    }))
  } catch (e) {
    console.error('Ошибка загрузки пользователей:', e)
  }
}

const isDirty = computed(() => {
  if (!original.value) return false
  return (
    form.company_name !== original.value.company_name ||
    form.director_position !== original.value.director_position ||
    form.director_name !== original.value.director_name ||
    Number(form.overtime_threshold) !== Number(original.value.overtime_threshold ?? 0) ||
    (form.hr_manager_id ?? null) !== (original.value.hr_manager_id ?? null) ||
    (form.security_specialist_id ?? null) !== (original.value.security_specialist_id ?? null) ||
    Number(form.print_font_fio) !== Number(original.value.print_font_fio ?? 17) ||
    Number(form.print_font_table) !== Number(original.value.print_font_table ?? 13) ||
    Number(form.print_font_summary) !== Number(original.value.print_font_summary ?? 12) ||
    Number(form.print_width_summary_base) !== Number(original.value.print_width_summary_base ?? 35) ||
    JSON.stringify(form.print_coef_summary || {}) !== JSON.stringify(original.value.print_coef_summary || {}) || form.print_zebra_color !== (original.value.print_zebra_color ?? '#a3a1a1') || Number(form.print_width_fio_coef) !== Number(original.value.print_width_fio_coef ?? 9) || Number(form.print_row_height_coef) !== Number(original.value.print_row_height_coef ?? 1) || form.print_zebra_enabled !== (original.value.print_zebra_enabled ?? true) || form.print_weekend_color !== (original.value.print_weekend_color ?? '#f0f0f0') || form.print_weekend_enabled !== (original.value.print_weekend_enabled ?? true) || Number(form.print_width_fio_coef) !== Number(original.value.print_width_fio_coef ?? 9) || Number(form.print_row_height_coef) !== Number(original.value.print_row_height_coef ?? 1) || form.print_zebra_enabled !== (original.value.print_zebra_enabled ?? true) || form.print_weekend_color !== (original.value.print_weekend_color ?? '#f0f0f0') || form.print_weekend_enabled !== (original.value.print_weekend_enabled ?? true)
  )
})

async function load() {
  loading.value = true
  error.value = ''
  try {
    const { data } = await api.get('/company-settings/')
    form.company_name = data.company_name || ''
    form.director_position = data.director_position || 'Генеральный директор'
    form.director_name = data.director_name || ''
    form.overtime_threshold = Number(data.overtime_threshold ?? 0)
    form.hr_manager_id = data.hr_manager_id ?? null
    form.security_specialist_id = data.security_specialist_id ?? null
    form.print_font_fio = Number(data.print_font_fio ?? 17)
    form.print_font_table = Number(data.print_font_table ?? 13)
    form.print_font_summary = Number(data.print_font_summary ?? 12)
    form.print_width_summary_base = Number(data.print_width_summary_base ?? 35)
    form.print_coef_summary = data.print_coef_summary || {}
    form.print_zebra_color = data.print_zebra_color || '#a3a1a1'
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
    original.value = { ...data }
  } catch (e) {
    error.value = e.response?.data?.detail || 'Не удалось загрузить настройки'
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!String(form.company_name).trim()) {
    error.value = 'Заполните название предприятия'
    return
  }
  if (!String(form.director_name).trim()) {
    error.value = 'Заполните ФИО руководителя'
    return
  }
  saving.value = true
  saved.value = false
  error.value = ''
  try {
    const { data } = await api.put('/company-settings/', {
      company_name: form.company_name.trim(),
      director_position: (form.director_position || 'Генеральный директор').trim(),
      director_name: form.director_name.trim(),
      overtime_threshold: Number(form.overtime_threshold) || 0,
      hr_manager_id: form.hr_manager_id ?? null,
      security_specialist_id: form.security_specialist_id ?? null,
      print_font_fio: Number(form.print_font_fio) || 17,
      print_font_table: Number(form.print_font_table) || 13,
      print_font_summary: Number(form.print_font_summary) || 12,
      print_width_summary_base: Number(form.print_width_summary_base) || 35,
      print_coef_summary: form.print_coef_summary || {},
      print_zebra_color: form.print_zebra_color || '#a3a1a1',
      print_width_fio_coef: Number(form.print_width_fio_coef) || 9,
      print_row_height_coef: Number(form.print_row_height_coef) || 1,
      print_zebra_enabled: form.print_zebra_enabled ?? true,
      print_weekend_color: form.print_weekend_color || '#f0f0f0',
      print_weekend_enabled: form.print_weekend_enabled ?? true,
      print_width_fio_coef: Number(form.print_width_fio_coef) || 9,
      print_row_height_coef: Number(form.print_row_height_coef) || 1,
      print_zebra_enabled: form.print_zebra_enabled ?? true,
      print_weekend_color: form.print_weekend_color || '#f0f0f0',
      print_weekend_enabled: form.print_weekend_enabled ?? true,
    })
    form.company_name = data.company_name
    form.director_position = data.director_position
    form.director_name = data.director_name
    form.overtime_threshold = Number(data.overtime_threshold ?? 0)
    form.hr_manager_id = data.hr_manager_id ?? null
    form.security_specialist_id = data.security_specialist_id ?? null
    form.print_font_fio = Number(data.print_font_fio ?? 17)
    form.print_font_table = Number(data.print_font_table ?? 13)
    form.print_font_summary = Number(data.print_font_summary ?? 12)
    form.print_width_summary_base = Number(data.print_width_summary_base ?? 35)
    form.print_coef_summary = data.print_coef_summary || {}
    form.print_zebra_color = data.print_zebra_color || '#a3a1a1'
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
    original.value = { ...data }
    saved.value = true
  } catch (e) {
    error.value = e.response?.data?.detail || 'Не удалось сохранить настройки'
  } finally {
    saving.value = false
  }
}

async function savePrintSettings() {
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
      print_zebra_color: form.print_zebra_color || '#a3a1a1',
      print_width_fio_coef: Number(form.print_width_fio_coef) || 9,
      print_row_height_coef: Number(form.print_row_height_coef) || 1,
      print_zebra_enabled: form.print_zebra_enabled ?? true,
      print_weekend_color: form.print_weekend_color || '#f0f0f0',
      print_weekend_enabled: form.print_weekend_enabled ?? true,
      print_width_fio_coef: Number(form.print_width_fio_coef) || 9,
      print_row_height_coef: Number(form.print_row_height_coef) || 1,
      print_zebra_enabled: form.print_zebra_enabled ?? true,
      print_weekend_color: form.print_weekend_color || '#f0f0f0',
      print_weekend_enabled: form.print_weekend_enabled ?? true,
    })
    form.print_font_fio = Number(data.print_font_fio ?? 17)
    form.print_font_table = Number(data.print_font_table ?? 13)
    form.print_font_summary = Number(data.print_font_summary ?? 12)
    form.print_width_summary_base = Number(data.print_width_summary_base ?? 35)
    form.print_coef_summary = data.print_coef_summary || {}
    form.print_zebra_color = data.print_zebra_color || '#a3a1a1'
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
    form.print_width_fio_coef = Number(data.print_width_fio_coef ?? 9)
    form.print_row_height_coef = Number(data.print_row_height_coef ?? 1)
    form.print_zebra_enabled = data.print_zebra_enabled ?? true
    form.print_weekend_color = data.print_weekend_color || '#f0f0f0'
    form.print_weekend_enabled = data.print_weekend_enabled ?? true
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
})
</script>

<style scoped>
.doc-preview {
  border: 1px solid #c8e6c9;
  border-radius: 8px;
  background: #f1f8e9;
  padding: 24px;
  min-height: 220px;
}

/* Разблокируем скролл для страницы настроек */
:deep(.v-application .v-main) {
  overflow: auto !important;
}

:deep(.v-application .v-container) {
  overflow: visible !important;
  min-height: auto !important;
  height: auto !important;
}

:deep(.v-card) {
  overflow: visible !important;
  height: auto !important;
}

:deep(.v-col), :deep(.v-row) {
  overflow: visible !important;
}
</style>
