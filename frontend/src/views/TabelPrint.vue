<template>
  <div class="t13-page" v-if="tabel">
    <!-- Шапка УТВЕРЖДАЮ -->
    <div class="t13-approve">
      <div class="approve-right">
        <div class="approve-label">УТВЕРЖДАЮ</div>
        <div class="approve-position">{{ directorPosition }}</div>
        <div class="approve-company">{{ companyName }}</div>
        <div class="approve-sign">_________________ {{ directorName }}</div>
        <div class="approve-date">"___" ____________ 20__г.</div>
      </div>
    </div>

    <!-- Заголовок -->
    <div class="t13-header">
      <h1 class="t13-title">Табель учёта рабочего времени за {{ monthName }} {{ tabel.year }} года</h1>
      <h2 class="t13-subtitle">Наименование структурного подразделения: {{ tabel.department_name || '—' }}</h2>
    </div>

    <!-- Таблица -->
    <table class="t13-table" :style="{ '--zebra-color': printSettings.zebra_color, '--fio-font': printSettings.font_fio + 'px', '--table-font': printSettings.font_table + 'px', '--summary-font': printSettings.font_summary + 'px', '--zebra-enabled': printSettings.zebra_enabled ? '1' : '0', '--weekend-color': printSettings.weekend_color, '--weekend-enabled': printSettings.weekend_enabled ? '1' : '0' }">
      <colgroup>
        <col style="width: 30px" />
        <col :style="{ width: printSettings.font_fio * printSettings.width_fio_coef + 'px' }" />
        <col v-for="d in tabel.days_in_month" :key="'d'+d" />
        <col
          v-for="col in printColumns"
          :key="'c'+col.key"
          :style="{
            width: (printSettings.width_summary_base * (printSettings.coef_summary[col.key] || getDefaultCoef(col.key))) + 'px'
          }"
        />
      </colgroup>
      <thead>
        <!-- Первый уровень заголовков -->
        <tr>
          <th rowspan="2" class="col-num">№</th>
          <th rowspan="2" class="col-fio">ФИО</th>
          <th :colspan="tabel.days_in_month" class="col-days-header">Числа месяца</th>
          <th v-for="col in printColumns" :key="col.key" rowspan="2" class="col-summary-header"
              :class="{ 'col-total-hours-header': col.key === 'total_hours' }">
            {{ col.label }}
          </th>
        </tr>
        <tr>
          <!-- Дни месяца -->
          <th v-for="d in tabel.days_in_month" :key="d" class="col-day-header"
              :style="dayColStyle"
              :class="{ 'cell-weekend': isWeekend(d), 'cell-holiday': isHoliday(d) }">
            <div class="day-name">{{ getDayOfWeekShort(d) }}</div>
            <div class="day-number">{{ d }}</div>
          </th>
        </tr>
      </thead>
      <tbody>
        <tr v-for="(row, idx) in tabel.entries" :key="row.employee_id" :style="{ height: printSettings.row_height_coef * 20 + 'px' }">
          <td class="col-num">{{ idx + 1 }}</td>
          <td class="col-fio">{{ formatShortName(row.full_name) }}</td>

          <!-- Дни месяца: ЧАСЫ (8.25) если определены, иначе код (К, В, О) -->
          <td v-for="d in tabel.days_in_month" :key="d" class="col-day-cell"
              :style="dayColStyle"
              :class="{ 'cell-weekend': isWeekend(d), 'cell-holiday': isHoliday(d) }">
            <div class="day-hours-only">{{ getCellDisplayValue(row.days[d], timeCodes) }}</div>
          </td>

          <!-- Итоговые колонки — ТОЧНО КАК В ТАБЕЛЕ ЗАПОЛНЕНИЯ (общий модуль tabelCalculations).
               Сверхурочные — две независимые колонки: overtime_total и overtime_hours -->
          <td v-for="col in printColumns" :key="col.key" class="col-summary-cell"
              :class="{ 'col-total-hours': col.key === 'total_hours' }">
            {{ summaryCellText(col, row) }}
          </td>
        </tr>
        <!-- Строка «ИТОГО» по отделу — суммирует все строки, как принято в Т-13 -->
        <tr v-if="tabel.entries.length" class="t13-total-row">
          <td :colspan="2 + tabel.days_in_month" class="col-total-label">ИТОГО</td>
          <td v-for="col in printColumns" :key="'tot-' + col.key" class="col-summary-cell"
              :class="{ 'col-total-hours': col.key === 'total_hours' }">
            {{ totalsCellText(col) }}
          </td>
        </tr>
      </tbody>
    </table>

    <!-- Итоги НЕ рассчитались (например, не загрузился справочник кодов) -->
    <div v-if="showCalcWarning" class="no-print calc-warning">
      ⚠ Не удалось рассчитать итоги (не загружен справочник «Коды часов»).
      Проверьте доступность сервера и обновите страницу.
    </div>

    <!-- Подписи внизу -->
    <div class="t13-signatures">
      <!-- СЛЕВА: составивший табель (должность, место для росписи, ФИО инициалами) -->
      <div class="signature-block signature-creator">
        <div class="creator-position">{{ createdPosition }}</div>
        <div class="creator-sign-line">
          <span class="sign-blank"></span>
          <span class="sign-name">{{ createdNameShort }}</span>
        </div>
      </div>

      <!-- ЦЕНТР: начальник отдела кадров (из настроек предприятия) -->
      <div class="signature-block">
        <div class="signature-label">Начальник отдела кадров</div>
        <div class="signature-line">_____________ {{ hrManagerName || '_________________' }}</div>
      </div>

      <!-- СПРАВА: специалист службы безопасности (из настроек предприятия) -->
      <div class="signature-block">
        <div class="signature-label">Специалист по безопасности</div>
        <div class="signature-line">_____________ {{ securitySpecialistName || '_________________' }}</div>
      </div>
    </div>

    <!-- Кнопка печати (не выводится на бумаге) -->
    <div class="no-print" style="margin-top: 20px; text-align: center;">
      <v-btn color="primary" prepend-icon="mdi-printer" @click="onPrintClick">
        Распечатать
      </v-btn>
      <v-btn color="success" variant="outlined" class="ml-2"
             prepend-icon="mdi-microsoft-excel" @click="exportToExcel">
        Экспорт в Excel
      </v-btn>
      <v-btn variant="outlined" class="ml-2" @click="$router.back()">
        Назад
      </v-btn>
    </div>
  </div>
  <div v-else class="t13-loading">
    <v-progress-circular indeterminate color="primary" />
  </div>
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, nextTick, watch, computed } from 'vue'
import { useRoute } from 'vue-router'
import api from '../api'
import {
  summaryColumns, calculateSummary, formatHours, fmtNum, getCellDisplayValue,
  dayOfWeekNames, MONTH_NAMES_RU, rawToHours, normalizeListResponse,
  formatShortName
} from '../utils/tabelCalculations'

const route = useRoute()
const tabel = ref(null)
const timeCodes = ref([])
const codesLoadError = ref(false)
const loadError = ref('')

// ===== ПЕРСОНАЛЬНЫЕ НАСТРОЙКИ ПЕЧАТИ =====
// Выбранные пользователем итоговые колонки (GET /api/user-print-settings/).
// Пустой список (настройки не загружены/ошибка) — показываются ВСЕ колонки.
const userPrintColumns = ref([])

const printColumns = computed(() => {
  if (!userPrintColumns.value.length) return summaryColumns
  const filtered = summaryColumns.filter(col => userPrintColumns.value.includes(col.key))
  // Защита: если сохранённые настройки не дали ни одной колонки — показать все
  return filtered.length ? filtered : summaryColumns
})

// ===== ШИРИНА КОЛОНОК ДНЕЙ МЕСЯЦА (вычисляется в JS) =====
// Итоговые колонки имеют фиксированные ширины (30px, «Итого часов» — 45px),
// № — 25px, Таб. № — 55px, ФИО — автоширина (min 100 / max 200).
// Колонки дней равномерно делят ВСЁ ОСТАВШЕЕСЯ пространство таблицы.
const dayColumnWidth = computed(() => 'auto')

// Inline-стиль для колонок дней (заголовки и ячейки) — одинаковая ширина
const dayColStyle = computed(() => ({}))

const monthName = computed(() => {
  if (!tabel.value) return ''
  return (MONTH_NAMES_RU[tabel.value.month - 1] || '').toLowerCase()
})

// Реквизиты шапки «УТВЕРЖДАЮ» — из настроек предприятия (если заданы),
// иначе нейтральные значения по умолчанию.
const settings = ref({})
const printSettings = ref({
  font_fio: 17,
  font_table: 13,
  font_summary: 12,
  width_summary_base: 35,
  coef_summary: {},
  width_fio_coef: 9,
  row_height_coef: 1,
  zebra_enabled: true,
  weekend_color: '#f0f0f0',
  weekend_enabled: true,
})
const companyName = computed(() => settings.value.company_name || 'ООО "ПОЛСПО"')
const directorName = computed(() => settings.value.director_name || 'Д.Г. Щербицкий')
const directorPosition = computed(() => settings.value.director_position || 'Генеральный директор')

// ===== ПОДПИСИ ВНИЗУ Т-13 =====
// Слева — составивший табель: должность и ФИО создателя (из ответа GET /tabels/{id}:
// created_by_name / created_by_position). Если должность не указана — «Должность не
// указана», если создатель не найден — прочерк.
const createdPosition = computed(() => {
  const p = (tabel.value?.created_by_position || '').trim()
  return p || 'Должность не указана'
})
const createdNameShort = computed(() => {
  const short = formatShortName(tabel.value?.created_by_name)
  return short || '_________________'
})
// Начальник отдела кадров и специалист СБ — из настроек предприятия
// (GET /company-settings/: hr_manager_name / security_specialist_name),
// иначе нейтральные значения по умолчанию.
const hrManagerName = computed(() => {
  const s = settings.value
  return s.hr_manager_name || s.hr_manager_full_name || 'Н.Д. Бубнова'
})
const securitySpecialistName = computed(() => {
  const s = settings.value
  return s.security_specialist_name || s.security_specialist_full_name || 'Д.И. Скриган'
})

const weekendSet = computed(() => new Set(tabel.value?.weekend_days || []))
const holidaySet = computed(() => new Set(tabel.value?.holiday_days || []))
function isWeekend(d) { return weekendSet.value.has(d) }
function isHoliday(d) { return holidaySet.value.has(d) }

function getDayOfWeekShort(d) {
  if (!tabel.value) return ''
  const date = new Date(tabel.value.year, tabel.value.month - 1, d)
  return dayOfWeekNames[date.getDay()]
}

// ===== КЛЮЧ ДАННЫХ ДЛЯ РАСЧЁТА ИТОГОВ =====
// Исправление бага «в итоговых столбцах при печати нет расчётов»: раньше
// расчёт запускался ровно ОДИН раз — сразу после первой загрузки данных.
// Если в этот момент справочник «Коды часов» ещё не дошёл (или страница
// открылась до готовности API), все коды в ячейках не распознавались,
// и итоговые колонки оставались пустыми НАВСЕГДА — даже после того, как
// справочник догружался. Теперь ключом служите и данные табеля, и сам
// справочник кодов: как только приходит ЛЮБОЕ из них — итоги пересчитываются.
const calcKey = computed(() => JSON.stringify([
  tabel.value ? {
    y: tabel.value.year, m: tabel.value.month, d: tabel.value.days_in_month,
    w: tabel.value.weekend_days || [], h: tabel.value.holiday_days || [],
    e: (tabel.value.entries || []).map(r => ({
      id: r.employee_id, n: r.norm_hours,
      dn: r.day_norms || {}, k1: r.kdu_work_days, k2: r.kdu_weekend_days,
      days: r.days || {},
    })),
  } : null,
  // нормализованный снимок справочника: код + часы + флаг графика + назначения
  (timeCodes.value || []).map(c => [
    c.code, Number(c.hours_day) || 0, Number(c.hours_night) || 0,
    !!c.use_schedule_hours, Number(c.weekend_hours) || 0,
    (c.destinations || []).join('|'),
  ]),
]))

// Итоги по строкам — расчёт через ОБЩИЙ МОДУЛЬ (идентичен TabelFill.vue),
// поэтому итоги в печати совпадают с табелем заполнения. Пересчитывается
// автоматически при любом изменении calcKey (см. выше).
const summaries = computed(() => {
  void calcKey.value // подписка: пересчёт при смене данных табеля/справочника
  const map = new Map()
  const t = tabel.value
  if (!t || !Array.isArray(t.entries)) return map
  for (const row of t.entries) {
    try {
      map.set(row.employee_id, calculateSummary(row, t, timeCodes.value))
    } catch (e) {
      console.error('Ошибка расчёта итогов для строки:', row && row.employee_id, e)
    }
  }
  return map
})

function summaryOf(row) {
  return summaries.value.get(row.employee_id) || {}
}

// ===== ФОРМАТ ИТОГОВ — КАК В ТАБЕЛЕ ЗАПОЛНЕНИЯ (TabelFill.vue) =====
// В табеле заполнения дни выводятся числом, часовые колонки — в формате
// «NчMм» (formatHours), а сверхурочные показывают «итого (только часы)»,
// например «21ч (5ч)». Печать использует те же правила, чтобы значения на
// бумаге совпадали с экраном один-в-один.

// Часы → «21ч» / «8ч30м» / «0ч»
function hoursText(v) {
  return formatHours(v)
}

// Универсальный вывод ячейки итоговой колонки (строка сотрудника).
// Сверхурочные — две обычные независимые колонки (overtime_total / overtime_hours),
// специального рендера больше нет.
function summaryCellText(col, row) {
  const s = summaryOf(row)
  if (col.unit === 'manual') return fmtNum(row[col.key] ?? 0)
  if (col.unit === 'hours') return hoursText(s[col.key])
  // days — просто число, как в табеле заполнения
  return String(Math.round(Number(s[col.key]) || 0))
}

// Универсальный вывод ячейки строки «ИТОГО».
function totalsCellText(col) {
  const t = totals.value
  if (col.unit === 'hours') return hoursText(t[col.key])
  return fmtNum(t[col.key])
}

// Данные ещё грузятся (табель или справочник кодов) — показываем явное
// состояние вместо молчаливых нулей/пустоты в итоговых колонках.
const dataReady = computed(() => !!tabel.value && Array.isArray(tabel.value.entries))
const codesPending = computed(() => dataReady.value && hasCodeValues.value && timeCodes.value.length === 0 && !codesLoadError.value)
const hasCodeValues = computed(() => {
  const t = tabel.value
  if (!t || !Array.isArray(t.entries)) return false
  return t.entries.some(r => Object.values(r.days || {}).some(v => {
    const s = String(v || '').trim()
    return s && rawToHours(s) === null
  }))
})

// Строка «ИТОГО»: сумма по всем сотрудникам (КДУ — тоже суммируются)
const totals = computed(() => {
  const res = {}
  summaryColumns.forEach(col => { res[col.key] = 0 })
  res.overtime_total = 0
  summaries.value.forEach(s => {
    summaryColumns.forEach(col => {
      // КДУ (unit === 'manual') не входят в summary — добавляются ниже из строк
      if (col.unit === 'manual') return
      res[col.key] += Number(s[col.key]) || 0
    })
  })
  // КДУ хранятся в строке (ручной ввод), не в summary
  if (tabel.value && Array.isArray(tabel.value.entries)) {
    for (const row of tabel.value.entries) {
      res.kdu_work_days += Number(row.kdu_work_days) || 0
      res.kdu_weekend_days += Number(row.kdu_weekend_days) || 0
    }
  }
  // округление
  summaryColumns.forEach(col => {
    res[col.key] = col.unit === 'hours' || col.unit === 'manual'
      ? Math.round(res[col.key] * 100) / 100
      : Math.round(res[col.key])
  })
  res.overtime_total = Math.round(res.overtime_total * 100) / 100
  return res
})

// Предупреждение, если в табеле есть данные, но ни один код не распознан
// (пустой/недогруженный справочник) — иначе пользователь видит «пустые» итоги
// и думает, что расчётов нет.
const showCalcWarning = computed(() => {
  const t = tabel.value
  if (!t || !Array.isArray(t.entries) || !t.entries.length) return false
  if (codesLoadError.value) return true
  const hasAnyValue = t.entries.some(r => Object.values(r.days || {}).some(v => String(v || '').trim()))
  const hasAnyNonNumeric = t.entries.some(r =>
    Object.values(r.days || {}).some(v => {
      const s = String(v || '').trim()
      return s && rawToHours(s) === null
    })
  )
  return hasAnyValue && hasAnyNonNumeric && timeCodes.value.length === 0
})

async function loadTabel() {
  // Табель и справочник кодов грузятся ПАРАЛЛЕЛЬНО и оба до конца, прежде чем
  // что-либо отобразится. Раньше табель мог отрисоваться раньше кодов — итоги
  // считались с пустым справочником и в печатной форме выходили пустыми.
  const raw = Array.isArray(route.params.id) ? route.params.id[0] : route.params.id
  const id = Number(raw)
  if (!Number.isInteger(id) || id <= 0) {
    console.error('Некорректный id табеля в URL:', raw)
    return
  }
  let tabelData = null
  try {
    const [tabelRes, codesRes] = await Promise.all([
      api.get(`/tabels/${id}`),
      api.get('/time-codes/').catch(e => {
        console.error('Ошибка загрузки справочника кодов часов:', e)
        codesLoadError.value = true
        return null
      })
    ])
    tabelData = tabelRes && tabelRes.data ? tabelRes.data : tabelRes
    // ИСПРАВЛЕНО: раньше здесь ожидался «голый» массив; если API возвращал
    // обёртку ({ items: [...] } и т.п.) или ответ уже был развёрнут,
    // timeCodes оставался пустым → ВСЕ итоговые колонки на печати были пусты.
    const codesRaw = codesRes && codesRes.data !== undefined ? codesRes.data : codesRes
    timeCodes.value = normalizeListResponse(codesRaw).filter(c => c && c.code)

    // ✅ Персональные настройки печати пользователя (какие итоговые колонки
    // показывать). Ошибка/пусто → userPrintColumns остаётся пустым →
    // printColumns покажет ВСЕ колонки (обратная совместимость).
    try {
      const settingsRes = await api.get('/api/user-print-settings/')
      const s = settingsRes && settingsRes.data !== undefined ? settingsRes.data : settingsRes
      userPrintColumns.value = Array.isArray(s.selected_columns) ? s.selected_columns : []
    } catch (e) {
      console.error('Ошибка загрузки настроек печати:', e)
      userPrintColumns.value = []  // Показать все колонки
    }
  } catch (e) {
    loadError.value = e && e.response && e.response.status === 403
      ? 'У вас нет доступа к этому табелю.'
      : 'Не удалось загрузить данные табеля. Проверьте доступность сервера и обновите страницу.'
    console.error('Ошибка загрузки табеля:', e)
    return
  }

  if (!tabelData) return
  // Defensive: нормализуем структуру данных табеля, чтобы расчёт итогов
  // не падал на отсутствии полей (entries/days/days_in_month).
  if (!Array.isArray(tabelData.entries)) tabelData.entries = []
  for (const row of tabelData.entries) {
    if (!row.days || typeof row.days !== 'object') row.days = {}
  }
  tabel.value = tabelData

  // Настройки предприятия — реквизиты шапки + настройки печати
  try {
    const res = await api.get('/company-settings/')
    const data = (res && res.data) || res || {}
    settings.value = data
    // Настройки печати табелей
    printSettings.value = {
      font_fio: Number(data.print_font_fio ?? 17),
      font_table: Number(data.print_font_table ?? 13),
      font_summary: Number(data.print_font_summary ?? 12),
      zebra_color: data.print_zebra_color || '#a3a1a1',
      width_fio_coef: Number(data.print_width_fio_coef ?? 9),
      row_height_coef: Number(data.print_row_height_coef ?? 1),
      zebra_enabled: data.print_zebra_enabled ?? true,
      weekend_color: data.print_weekend_color || '#f0f0f0',
      weekend_enabled: data.print_weekend_enabled ?? true,
      width_summary_base: Number(data.print_width_summary_base ?? 35),
      coef_summary: data.print_coef_summary || {},
    }
  } catch (e) {
    /* используем значения по умолчанию */
  }
}

import * as XLSX from 'xlsx-js-style'

function exportToExcel() {
  if (!tabel.value) return
  const t = tabel.value
  const dim = t.days_in_month || 31

  const header = ['№', 'ФИО',
    ...Array.from({ length: dim }, (_, i) => String(i + 1)),
    ...printColumns.value.map(c => c.label)]

  const rows = [header]

  t.entries.forEach((row, idx) => {
    const s = summaryOf(row)
    rows.push([
      idx + 1,
      formatShortName(row.full_name),
      ...Array.from({ length: dim }, (_, i) =>
        getCellDisplayValue(row.days[i + 1], timeCodes.value)),
      ...printColumns.value.map(c =>
        c.unit === 'manual' ? Number(row[c.key]) || 0 : Number(s[c.key]) || 0)
    ])
  })

  if (t.entries.length) {
    const tot = totals.value
    rows.push([
      'ИТОГО', '',
      ...Array.from({ length: dim }, () => ''),
      ...printColumns.value.map(c => Number(tot[c.key]) || 0)
    ])
  }

  const ws = XLSX.utils.aoa_to_sheet(rows)

  // ===== БАЗОВЫЕ СТИЛИ: границы + шрифт на ВСЕ ячейки =====
  const thin = { style: 'thin', color: { rgb: '000000' } }
  const BORDER = { top: thin, bottom: thin, left: thin, right: thin }
  const FONT = { name: 'Times New Roman', sz: 11 }

  const range = XLSX.utils.decode_range(ws['!ref'])
  const FIRST_DAY_COL = 2  // было 4, стало 2 после удаления колонок
  const LAST_DAY_COL = 2 + dim - 1

  for (let r = range.s.r; r <= range.e.r; r++) {
    for (let c = range.s.c; c <= range.e.c; c++) {
      const ref = XLSX.utils.encode_cell({ r, c })
      if (!ws[ref]) ws[ref] = { t: 's', v: '' }

      // выравнивание: ФИО — слева, остальное — по центру
      const align = (c === 1)
        ? { horizontal: 'left', vertical: 'center' }
        : { horizontal: 'center', vertical: 'center' }

      ws[ref].s = { font: FONT, border: BORDER, alignment: align }
    }
  }

  // ===== НАЛОЖЕНИЕ: заголовок =====
  for (let c = 0; c <= range.e.c; c++) {
    const ref = XLSX.utils.encode_cell({ r: 0, c })
    ws[ref].s = {
      font: { ...FONT, bold: true },
      border: BORDER,
      fill: { patternType: 'solid', fgColor: { rgb: 'D9E1F2' } },
      alignment: { horizontal: 'center', vertical: 'center', wrapText: true }
    }
  }

  // ===== НАЛОЖЕНИЕ: цвета выходных/праздников в днях + будущие коды =====
  const weekendSet = new Set(t.weekend_days || [])
  const holidaySet = new Set(t.holiday_days || [])

  for (let r = 1; r <= range.e.r; r++) {
    for (let c = FIRST_DAY_COL; c <= LAST_DAY_COL; c++) {
      const day = c - FIRST_DAY_COL + 1
      const ref = XLSX.utils.encode_cell({ r, c })
      let rgb = 'FFFFFF'
      if (holidaySet.has(day)) rgb = 'FFF3CD'
      else if (weekendSet.has(day)) rgb = 'F0F0F0'

      // 🚀 будущая доработка — цвета по кодам:
      // const code = String(ws[ref].v || '')
      // if (code === 'О') rgb = 'FFE4E1'
      // if (code === 'К') rgb = 'E2F0D9'

      ws[ref].s = { ...ws[ref].s, fill: { patternType: 'solid', fgColor: { rgb } } }
    }
  }

  // ===== НАЛОЖЕНИЕ: строка ИТОГО — жирный + серый фон =====
  if (t.entries.length) {
    const last = range.e.r
    for (let c = 0; c <= range.e.c; c++) {
      const ref = XLSX.utils.encode_cell({ r: last, c })
      ws[ref].s = {
        font: { ...FONT, bold: true },
        border: BORDER,
        fill: { patternType: 'solid', fgColor: { rgb: 'F7F7F7' } },
        alignment: (c === 1 || c === 2)
          ? { horizontal: 'left', vertical: 'center' }
          : { horizontal: 'center', vertical: 'center' }
      }
    }
  }

  // ширины колонок
  ws['!cols'] = header.map((h, i) => {
    if (i < 2) return { wch: i === 1 ? 24 : 6 }
    if (i >= FIRST_DAY_COL && i <= LAST_DAY_COL) return { wch: 5 }
    return { wch: 12 }
  })

  const wb = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(wb, ws, 'Табель')
  XLSX.writeFile(wb, `tabel-${route.params.id}-export.xlsx`)
}

function printTable() {
  doPrint()
}

// ===== ГАРАНТИЯ АКТУАЛЬНЫХ ИТОГОВ ПРИ ПЕЧАТИ =====
// Браузер печатает текущий DOM. Если в момент Ctrl+P итоги ещё не досчитаны
// (данные/справочник кодов грузятся асинхронно или открыт системный диалог
// печати до готовности), в итоговых колонках окажутся пустые ячейки.
// Поэтому перед каждой печатью принудительно перезагружаем данные и ждём
// полной перерисовки таблицы, и только потом вызываем window.print().
let printing = false

async function ensureFreshData() {
  try {
    await loadTabel()
  } catch (e) {
    console.error('Не удалось обновить данные перед печатью:', e)
  }
  await nextTick()
}

function doPrint() {
  if (printing) return
  printing = true
  ensureFreshData().finally(() => {
    // двойной nextTick: к этому моменту Vue гарантированно отрисует
    // пересчитанные итоговые значения в DOM
    nextTick(() => nextTick(() => {
      printing = false
      window.print()
    }))
  })
}

// ===== ПЕЧАТЬ В НОВОМ ОКНЕ — РЕШЕНИЕ «В ИТОГОВЫХ СТОЛБЦАХ ПРИ ПЕЧАТИ НЕТ РАСЧЁТОВ» =====
// Браузер строит предпросмотр печати из ДОКУМЕНТА, в котором вызван print().
// Если печать вызывается на другой странице (например, пользователь нажал
// Ctrl+P, находясь ещё на табеле заполнения), печатается тот DOM — и в нём
// расчётов нет. Поэтому кнопка «Распечатать» открывает новое окно, полностью
// копирует в него ОТОБРАЖЁННУЮ таблицу (уже с посчитанными итогами), ждёт
// загрузки стилей и вызывает print() внутри нового документа — там всегда
// актуальные расчёты. Старое окно остаётся фоном для системного Ctrl+P.
let printWin = null

async function openPrintWindow() {
  await nextTick()
  const node = document.querySelector('.t13-page')
  if (!node) return false
  const win = window.open('', '_blank', 'width=1400,height=900')
  if (!win) return false // браузер заблокировал всплывающее окно
  printWin = win
  const styles = Array.from(document.querySelectorAll('style, link[rel="stylesheet"]'))
    .map(n => n.outerHTML).join('\n')
  // Принудительные поля печати: в новом окне scoped-стили компонента могут
  // не дойти до @page, поэтому добавляем отдельный (последний) <style> —
  // он имеет приоритет над скопированными.
  const printStyles = `
<style>
  @media print {
    @page {
      size: A3 landscape;
      margin-top: 8mm !important;
      margin-right: 8mm !important;
      margin-bottom: 8mm !important;
      margin-left: 8mm !important;
    }
    html, body {
      margin: 0 !important;
      padding: 8mm !important;   /* запасной вариант, если браузер переопределил @page */
      box-sizing: border-box;
    }
    .t13-page {
      padding: 0 !important;
      margin: 0 !important;
      width: 100%;
      max-width: 100%;
      box-sizing: border-box;
    }
    .t13-table {
      width: 100% !important;
      max-width: 100% !important;
      box-sizing: border-box;
    }
  }


.t13-table tbody tr:nth-child(even) td:where(:not(:has(~ td))) {
  /* placeholder */
}

/* Отключение зебры */
.t13-table[style*="--zebra-enabled: 0"] tbody tr:nth-child(even) td {
  background-color: #ffffff !important;
}


/* Отключение подсветки выходных */
.t13-table[style*="--weekend-enabled: 0"] tbody tr td.cell-weekend.cell-weekend.cell-weekend,
.t13-table[style*="--weekend-enabled: 0"] tbody tr td.cell-holiday.cell-holiday.cell-holiday {
  background-color: #ffffff !important;
}
</style>`
  const html = node.cloneNode(true)
  const noPrintEls = html.querySelectorAll('.no-print')
  for (const el of noPrintEls) el.parentNode.removeChild(el)
  win.document.open()
  win.document.write(
    '<!doctype html><html lang="ru"><head><meta charset="utf-8">' +
    '<title>Табель Т-13 — печать</title>' + styles + printStyles + '</head><body>' +
    html.outerHTML + '</body></html>'
  )
  win.document.close()
  // даём новому окну применить стили и отрисовать таблицы перед диалогом печати
  await new Promise(res => setTimeout(res, 350))
  try { win.focus() } catch (e) { /* noop */ }
  win.print()
  return true
}

async function onPrintClick() {
  if (printing) return
  printing = true
  try {
    await loadTabel()          // свежие данные + справочник кодов
    await nextTick()           // Vue пересчитает итоги (summaries/totals)
    const ok = await openPrintWindow()
    if (!ok) {
      // fallback: печать текущего окна после полной перерисовки
      await nextTick()
      window.print()
    }
  } finally {
    printing = false
  }
}

const onBeforePrint = () => {
  // beforeprint синхронный и не даёт дождаться асинхронного расчёта, но если
  // данные уже загружены — итоги в текущем документе актуальны; дополнительно
  // запускаем обновление на случай «печатают прямо из-под Ctrl+P».
  if (!printing) ensureFreshData()
}

const onAfterPrint = () => { printing = false }

watch(() => route.params.id, (newId, oldId) => {
  if (newId && newId !== oldId) loadTabel()
})

onMounted(() => {
  loadTabel()
  window.addEventListener('beforeprint', onBeforePrint)
  window.addEventListener('afterprint', onAfterPrint)
})

onBeforeUnmount(() => {
  window.removeEventListener('beforeprint', onBeforePrint)
  window.removeEventListener('afterprint', onAfterPrint)
})

// Коэффициенты по умолчанию (если не заданы в настройках)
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
</script>

<style scoped>
.t13-page {
  padding: 10mm;
  background: white;
  color: #000;
  font-family: 'Times New Roman', Times, serif;
}

.t13-loading {
  display: flex;
  justify-content: center;
  padding: 40px;
}

/* ===== Шапка УТВЕРЖДАЮ ===== */
.t13-approve {
  display: flex;
  justify-content: flex-end;
  margin-bottom: 20px;
}

.approve-right {
  text-align: left;
  font-size: 11px;
}

.approve-label {
  font-weight: bold;
  margin-bottom: 5px;
}

.approve-position,
.approve-company {
  margin-bottom: 3px;
}

.approve-sign {
  margin-top: 10px;
  margin-bottom: 5px;
}

.approve-date {
  font-size: 10px;
}

/* ===== Заголовок (компактный) ===== */
.t13-header {
  text-align: center;
  margin-bottom: 10px;         /* Уменьшили с 15px */
}

.t13-title {
  font-size: 14px;
  font-weight: bold;
  margin-bottom: 5px;          /* Уменьшили с 8px */
}

.t13-subtitle {
  font-size: var(--summary-font, 12px);
  font-weight: normal;
  margin-bottom: 10px;         /* Уменьшили с 15px */
}

/* ===== Таблица (единый шрифт 13px, авто-распределение места) ===== */
.t13-table {
  width: 100%;
  border-collapse: collapse;
  /* Раскладка через colgroup: №=30px, ФИО=154px, дни=20px, итоги=35px */
  table-layout: fixed !important;
  font-size: 17px !important;  /* УВЕЛИЧЕННЫЙ РАЗМЕР ШРИФТА */
  line-height: 0.9 !important; /* Минимальная высота строки */
}

.t13-table th,
.t13-table td {
  border: 1px solid #000;
  padding: 0 2px !important;
  margin: 0 !important;
  text-align: center;
  vertical-align: middle;
  line-height: 0.9 !important; /* Минимальная высота строки */
  overflow: hidden;
  white-space: nowrap;
}

.col-num {
  width: 25px !important;      /* ФИКСИРОВАННАЯ ширина */
  min-width: 25px !important;
  max-width: 25px !important;
  font-size: var(--fio-font, 17px) !important;  /* Увеличенный шрифт */
  font-weight: bold;
  line-height: 0.9 !important;
}

.col-fio {
  /* ФИО — АВТОШИРИНА по самому длинному ФИО в таблице (формат
     «Фамилия И.О.»): width: auto + nowrap => колонка занимает ровно
     столько, сколько нужно длиннейшему ФИО. max-width: 154px не даст
     ей разъехаться при экстремально длинных фамилиях. */
  width: auto !important;
  min-width: 100px !important;    /* Минимум — чтобы колонка не схлопнулась */
  max-width: 154px !important;    /* Максимум — защита от переполнения */
  white-space: nowrap !important;  /* ФИО всегда в одну строку */
  overflow-wrap: normal;           /* Никаких разрывов длинных слов */
  word-break: normal;
  overflow: hidden;                /* Обрезка сверх max-width */
  text-overflow: ellipsis;         /* Многоточие при переполнении */
  text-align: left !important;     /* Выравнивание по левому краю */
  font-size: var(--fio-font, 17px) !important;      /* Увеличенный шрифт */
  font-weight: 500;
  line-height: 0.9 !important;
}

.col-days-header {
  font-weight: bold;
  font-size: var(--fio-font, 17px);             /* Увеличенный шрифт */
}

/* Колонки дней: ширина задаётся ЧЕРЕЗ INLINE-STYLES из JavaScript
   (computed dayColumnWidth) — все колонки дней получают ОДИНАКОВУЮ
   ширину, равномерно заполняющую оставшееся после №/ФИО/Таб.№/итогов
   пространство таблицы. Здесь только минимум и компактные отступы. */
.col-day-header {  /* Компактно */
  font-size: var(--table-font, 15px) !important;  /* Увеличенный шрифт */
  line-height: 0.9 !important; /* Минимальная высота */
  padding: 0 !important;       /* Без отступов — компактно */
  height: auto !important;
  margin: 0 !important;
}

.day-name {
  font-size: 9px !important;   /* Сокращённый день недели — совсем мелкий */
  font-weight: 600;
  color: #666;
  line-height: 0.9 !important;
  padding: 0 !important;
  margin: 0 !important;
}

.day-number {
  font-size: 11px !important;
  font-weight: bold;
  line-height: 0.9 !important;
  padding: 0 !important;
  margin: 0 !important;
}

/* Ячейка дня: ЧАСЫ (8.25) если есть, иначе код (К, В, О) —
   ширина задаётся inline-стилем из JS (та же, что у заголовков дней) */
.col-day-cell {  /* Компактно */
  padding: 0 !important;       /* Без отступов */
  margin: 0 !important;
  height: auto !important;
  line-height: 0.9 !important; /* Минимальная высота строки */
  font-size: var(--table-font, 15px) !important;
  white-space: nowrap !important; /* Значение всегда в одну строку */
}

.day-hours-only {
  font-size: var(--table-font, 15px) !important;  /* Увеличенный шрифт */
  line-height: 0.9 !important; /* Минимальная высота строки */
  color: #000;
  text-align: center;
  padding: 0 !important;       /* Убрали padding */
  margin: 0 !important;        /* Убрали margin */
  display: block;
  word-break: normal;
  overflow: visible;           /* Не резать: при нехватке места значение видно целиком */
}

/* Подсветка: выходные — серый, праздники — жёлтый */
.t13-table tbody tr td.cell-weekend.cell-weekend.cell-weekend {
  background-color: var(--weekend-color, #f0f0f0) !important;
}

.t13-table tbody tr td.cell-holiday.cell-holiday.cell-holiday {
  background-color: #fff3cd !important;
}

/* Выходные и праздники — такой же компактный крупный шрифт */
.cell-weekend .day-hours-only,
.cell-holiday .day-hours-only {
  font-size: var(--table-font, 15px) !important;
}

/* ИТОГОВЫЕ КОЛОНКИ — ВЕРТИКАЛЬНЫЕ заголовки (как в оригинальной форме Т-13),
   ФИКСИРОВАННАЯ ширина 30px («Итого часов» — 45px). Колонки дней получают
   всё оставшееся пространство (ширина считается в JS, inline-styles). */
.col-summary-header {
  width: 35px !important;
  min-width: 35px !important;
  max-width: 35px !important;
  font-size: 9px !important;
  font-weight: bold;
  writing-mode: vertical-rl !important;  /* ✅ ВЕРТИКАЛЬНЫЙ текст */
  text-orientation: mixed !important;
  transform: rotate(180deg) !important;  /* Читаем снизу вверх */
  white-space: nowrap !important;        /* Без переноса — текст по высоте ячейки */
  text-align: center;
  padding: 2px 1px !important;
  height: 120px !important;              /* Фиксированная высота под вертикальный текст */
}

/* Итоговые ЯЧЕЙКИ — фиксированная ширина 30px (как заголовки), значения
   (часы/дни) всегда в одну строку, 13px по центру */
.col-summary-cell {
  width: 35px !important;
  min-width: 35px !important;
  max-width: 35px !important;
  font-size: var(--summary-font, 12px) !important;  /* Увеличенный шрифт */
  font-weight: 500;
  padding: 0 !important;       /* Без отступов */
  line-height: 0.9 !important;
  text-align: center;
  white-space: nowrap !important; /* Значение всегда в одну строку */
}

/* Колонка «Итого часов» — шире остальных итоговых колонок */
.col-total-hours-header {
  width: 62px !important;
  min-width: 62px !important;
  max-width: 62px !important;
  height: 120px !important;
}

.col-total-hours {
  width: 62px !important;
  min-width: 62px !important;
  max-width: 62px !important;
}

/* Строка ИТОГО */
.t13-total-row td {
  font-weight: bold;
  background-color: #f7f7f7;
}

.col-total-label {
  text-align: right;
  padding-right: 6px !important;
  font-size: var(--fio-font, 17px);             /* Увеличенный шрифт */
  letter-spacing: 2px;
}

/* Предупреждение о нерассчитанных итогах (только на экране, не при печати) */
.calc-warning {
  margin-top: 10px;
  padding: 8px 12px;
  border: 1px solid #d32f2f;
  border-radius: 4px;
  color: #d32f2f;
  background: #ffebee;
  font-size: 12px;
}

/* ===== Подписи (компактные) ===== */
.t13-signatures {
  margin-top: 15px;            /* Уменьшили с 30px */
  display: flex;
  justify-content: space-between;
  gap: 10px;                   /* Уменьшили с 20px */
}

.signature-block {
  flex: 1;
}

.signature-label {
  font-size: 10px;
  font-weight: bold;
  margin-bottom: 10px;         /* Уменьшили с 20px */
}

.signature-line {
  font-size: 10px;
}

/* Должность составившего табель (подпись слева внизу) */
.signature-position {
  font-size: 10px;
  font-style: italic;
  color: #333;
  margin-bottom: 3px;
}

.signature-name {
  font-size: 10px;
}

/* Блок составившего табель — слева внизу */
.signature-creator {
  text-align: left;
}

.creator-position {
  font-size: 11px;
  font-weight: normal;
  margin-bottom: 2px;  /* Без лишнего пробела между должностью и строкой росписи */
  line-height: 1.2;
}

.creator-sign-line {
  display: flex;
  align-items: baseline;
  gap: 5px;  /* Минимальный отступ между линией и ФИО */
  font-size: 11px;
}

.sign-blank {
  display: inline-block;
  width: 80px;              /* Короткая фиксированная линия для росписи */
  height: 14px;
  border-bottom: 1px solid #000;  /* Линия рисуется через CSS вместо подчёркиваний */
  vertical-align: bottom;
}

.sign-name {
  font-size: 11px;
  font-weight: normal;
  white-space: nowrap;
}

/* ===== Печать ===== */
@media print {
  /* A3 landscape — шире, вмещает все колонки; поля 8мм.
     Каждую сторону задаём отдельно и с !important — Chrome иначе
     подставляет свои поля по умолчанию (~1.5мм). */
  @page {
    size: A3 landscape;
    margin-top: 8mm !important;
    margin-right: 8mm !important;
    margin-bottom: 8mm !important;
    margin-left: 8mm !important;
  }

  html,
  body {
    margin: 0 !important;
    padding: 8mm !important;   /* Запасной вариант: поля через padding,
                                  если браузер переопределил @page margin */
    box-sizing: border-box;
    font-size: 17px;           /* Увеличенный шрифт */
    line-height: 0.9;
  }

  .no-print {
    display: none !important;
  }

  .t13-page {
    padding: 0 !important;       /* Поля даёт только @page / body */
    margin: 0 !important;
    width: 100%;
    max-width: 100%;
    box-sizing: border-box;
  }

  .t13-table {
    font-size: var(--fio-font, 17px) !important;  /* ЕДИНЫЙ РАЗМЕР при печати */
    line-height: 0.9 !important;
    /* table-layout управляется через colgroup */
  }

  .t13-table th,
  .t13-table td {
    padding: 0 2px !important;
    line-height: 0.9 !important;
    overflow: hidden;
    white-space: nowrap;
  }

  /* ФИО — АВТОШИРИНА по самому длинному ФИО при печати (как на экране),
     min 100px / max 200px, выравнивание по левому краю */
  .col-fio {
    width: auto !important;
    min-width: 100px !important;
    max-width: 154px !important;
    white-space: nowrap !important;
    overflow-wrap: normal !important;
    word-break: normal !important;
    overflow: hidden !important;
    text-overflow: ellipsis !important;
    text-align: left !important;
  }

  .col-num {
    width: 25px !important;
    min-width: 25px !important;
    max-width: 25px !important;
  }

  /* Дни — ширина задаётся через dayColumnWidth, после №/ФИО/итогов */
  .col-day-header,
  .col-day-cell {
  }

  /* Итоговые колонки при печати — ВЕРТИКАЛЬНЫЕ заголовки, фиксированные ширины */
  .col-summary-header {
    width: 35px !important;
    min-width: 35px !important;
    max-width: 35px !important;
    writing-mode: vertical-rl !important;
    text-orientation: mixed !important;
    transform: rotate(180deg) !important;
    white-space: nowrap !important;
    font-size: 9px !important;
    height: 120px !important;
  }

  .col-summary-cell {
    width: 35px !important;
    min-width: 35px !important;
    max-width: 35px !important;
    font-size: var(--summary-font, 12px) !important;
    white-space: nowrap !important;
  }

  .col-total-hours-header {
    width: 62px !important;
    min-width: 62px !important;
    max-width: 62px !important;
    height: 120px !important;
  }

  .col-total-hours {
    width: 62px !important;
    min-width: 62px !important;
    max-width: 62px !important;
  }

  /* Сохранить фоновые цвета ячеек при печати */
  * {
    -webkit-print-color-adjust: exact !important;
    print-color-adjust: exact !important;
  }

  /* Печать только формы Т-13: скрываем всё остальное на странице
     (навигация сайта, кнопки) — иначе в предпросмотре вместо расчётов
     печатается чужой DOM. */
  body * {
    visibility: hidden;
  }
  .t13-page,
  .t13-page * {
    visibility: visible;
  }
  .t13-page {
    position: absolute;
    left: 0;
    top: 0;
    width: 100%;
  }

  /* Принудительные поля 8мм. Каждую сторону задаём отдельно и с
     !important — Chrome иначе подставляет свои поля из диалога печати. */
  @page {
    size: A3 landscape;
    margin-top: 8mm !important;
    margin-right: 8mm !important;
    margin-bottom: 8mm !important;
    margin-left: 8mm !important;
  }

  html,
  body {
    margin: 0 !important;
    padding: 8mm !important;   /* Запасной вариант: поля через padding,
                                  если браузер переопределил @page margin */
    box-sizing: border-box;
  }

  .t13-page {
    padding: 0 !important;     /* Поля даёт только @page / body */
    margin: 0 !important;
    max-width: 100%;
    box-sizing: border-box;
  }
}

/* Чередование фона строк (zebra striping) для удобства проверки */
.t13-table tbody tr:nth-child(even) td {
  background-color: var(--zebra-color, #a3a1a1) !important;
}

.t13-table tbody tr:nth-child(odd) td {
  background-color: #ffffff !important;
}

/* Выходные/праздники сохраняют свой цвет поверх чередования 
.t13-table tbody tr:nth-child(even) td.cell-weekend {
  background-color: #f0f0f0 !important;
}*/

.t13-table tbody tr:nth-child(even) td.t13-table tbody tr td.cell-holiday {
  background-color: #fff3cd !important;
}






.t13-table tbody tr:nth-child(even) td:where(:not(:has(~ td))) {
  /* placeholder */
}

/* Отключение зебры */
.t13-table[style*="--zebra-enabled: 0"] tbody tr:nth-child(even) td {
  background-color: #ffffff !important;
}


/* Отключение подсветки выходных */
.t13-table[style*="--weekend-enabled: 0"] tbody tr td.cell-weekend,
.t13-table[style*="--weekend-enabled: 0"] tbody tr td.cell-holiday {
  background-color: #ffffff !important;
}
</style>
