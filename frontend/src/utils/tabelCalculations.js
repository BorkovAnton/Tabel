// Общие функции расчёта итогов табеля
// Используется в TabelFill.vue и TabelPrint.vue — чтобы итоги в печатной
// форме Т-13 РБ ТОЧНО совпадали с тем, что видит пользователь в табеле.
//
// ВАЖНО: в ячейках могут быть ТОЛЬКО коды из справочника «Коды часов».
// Ручной числовой ввод не используется. Направления (destinations) кода
// определяют, в какие итоговые колонки он попадает.

export const MONTH_NAMES_RU_GENITIVE = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
  'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']

export const MONTH_NAMES_RU = ['Январь', 'Февраль', 'Март', 'Апрель', 'Май', 'Июнь', 'Июль', 'Август', 'Сентябрь', 'Октябрь', 'Ноябрь', 'Декабрь']

export const DAY_NAMES_RU_FULL = ['Воскресенье', 'Понедельник', 'Вторник', 'Среда', 'Четверг', 'Пятница', 'Суббота']

export const dayOfWeekNames = ['вс', 'пн', 'вт', 'ср', 'чт', 'пт', 'сб']

// ===== Нормализация ответов API =====
export function normalizeListResponse(data) {
  if (Array.isArray(data)) return data
  if (data && Array.isArray(data.items)) return data.items
  if (data && Array.isArray(data.data)) return data.data
  if (data && Array.isArray(data.results)) return data.results
  return []
}

// Унификация ключа для сравнения кодов: trim + lowercase + удаление
// пробелов/дефисов («Я-Р» == «ЯР», «8 с» == «8с»).
function canonCode(s) {
  return normalizeCodeKey(s).replace(/[\s\-]/g, '')
}

// Unicode-устойчивая замена похожих латинских букв кириллицей (е↔є, i↔і и т.п.)
function foldChars(s) {
  const map = { 'е': 'е', 'є': 'е', 'i': 'и', 'і': 'и', 'ј': 'и' }
  return String(s).split('').map(ch => map[ch] || ch).join('')
}

// Есть ли у кода собственные часы (рабочий код).
function codeHasHours(codeObj) {
  return !!codeObj && ((Number(codeObj.hours_day) || 0) > 0 ||
    (Number(codeObj.hours_night) || 0) > 0 ||
    !!codeObj.use_schedule_hours)
}

// Неявочные колонки: день НЕ является фактической работой.
const ABSENCE_DESTS = ['vacation', 'sick', 'admin_leave', 'other_absence']

// Нормализация направления (destination) кода: регистронезависимо, с
// поддержкой русских названий из UI и канонических ключей расчёта.
const DEST_ALIASES = {
  'часы по тарифу': 'tariff_hours',
  'тариф': 'tariff_hours',
  'тарифные часы': 'tariff_hours',
  'фактической работы': 'fact_days',
  'фактическая работа': 'fact_days',
  'факт': 'fact_days',
  'фактические дни': 'fact_days',
  'явка': 'fact_days',
  'итого часов': 'total_hours',
  'итого': 'total_hours',
  'сверхурочные часы': 'overtime_hours',
  'сверхурочные': 'overtime_hours',
  'ot_hours': 'overtime_hours',
  'сверхурочные дни': 'overtime_days',
  'ночные часы': 'night_hours',
  'дневные часы': 'day_hours',
  'выходные и праздничные дни': 'weekend_holiday',
  'выходные и праздн.': 'weekend_holiday',
  'выходные/праздники': 'weekend_holiday',
  'трудовой отпуск': 'vacation',
  'отпуск': 'vacation',
  'болезнь': 'sick',
  'больничный': 'sick',
  'с разрешения администрации': 'admin_leave',
  'другие неявки': 'other_absence',
  'неявка': 'other_absence',
}

export function normalizeDest(d) {
  const s = String(d ?? '').trim().toLowerCase()
  if (!s) return ''
  if (DEST_ALIASES[s]) return DEST_ALIASES[s]
  const flat = s.replace(/[\s\-]+/g, '_')
  if (DEST_ALIASES[flat]) return DEST_ALIASES[flat]
  return s.replace(/\s+/g, '_')
}

// Эффективные destinations кода: только явные назначения из справочника.
// Если destinations пусты — код не попадает ни в одну итоговую колонку.
export function effectiveDests(codeObj) {
  const explicit = Array.isArray(codeObj && codeObj.destinations)
    ? codeObj.destinations.map(normalizeDest).filter(Boolean)
    : []
  if (explicit.length > 0) return [...new Set(explicit)]
  return []
}

// Итоговые колонки
export const summaryColumns = [
  { key: 'fact_days', label: 'фактической работы', unit: 'days' },
  { key: 'vacation', label: 'трудовой отпуск', unit: 'days' },
  { key: 'sick', label: 'болезнь', unit: 'days' },
  { key: 'admin_leave', label: 'с разрешения администрации', unit: 'days' },
  { key: 'weekend_holiday', label: 'выходные и праздн.', unit: 'days' },
  { key: 'other_absence', label: 'Другие неявки', unit: 'days' },
  { key: 'overtime_days', label: 'сверхурочные дни', unit: 'days' },
  { key: 'overtime_total', label: 'Сверхурочные часы итого', unit: 'hours' },
  { key: 'overtime_hours', label: 'Сверхурочные часы без дней', unit: 'hours' },
  { key: 'night_hours', label: 'ночные часы', unit: 'hours' },
  { key: 'kdu_work_days', label: 'КДУ', unit: 'manual' },
  { key: 'kdu_weekend_days', label: 'КДУ вых. дня', unit: 'manual' },
  { key: 'tariff_hours', label: 'Часы по тарифу', unit: 'hours' },
  { key: 'total_hours', label: 'Итого часов', unit: 'hours' }
]

// Форматирование ФИО: "Борков Антон Петрович" → "Борков А.П."
export function formatShortName(fullName) {
  if (!fullName) return ''
  const parts = String(fullName).trim().split(/\s+/)
  if (parts.length >= 3) {
    return `${parts[0]} ${parts[1][0].toUpperCase()}.${parts[2][0].toUpperCase()}.`
  } else if (parts.length === 2) {
    return `${parts[0]} ${parts[1][0].toUpperCase()}.`
  } else {
    return parts[0]
  }
}

// Форматирование часов: 8.5 → «8ч30м», 21 → «21ч», 0 → «0ч»
export function formatHours(hours) {
  const v = Math.round((Number(hours) || 0) * 60) / 60
  if (!v) return '0ч'
  const h = Math.floor(v)
  const m = Math.round((v - h) * 60)
  if (m === 0) return `${h}ч`
  return `${h}ч${m}м`
}

// Число без хвостовых нулей: 8.50 → «8.5», 8 → «8»
export function fmtNum(n) {
  const v = Number(n) || 0
  return String(Number(v.toFixed(2)))
}

// Разбор числового значения ячейки («8.5», «8ч15м», «8:15») в часы
export function rawToHours(s) {
  const str = String(s ?? '').trim().replace(',', '.')
  let m = str.match(/^(\d+(?:\.\d+)?)\s*ч\s*(\d+)?\s*м?$/)
  if (m) return Number(m[1]) + (Number(m[2] || 0) / 60)
  m = str.match(/^(\d+)\s*:\s*(\d+)$/)
  if (m) return Number(m[1]) + Number(m[2]) / 60
  m = str.match(/^(\d+(?:\.\d+)?)$/)
  if (m) return Number(m[1])
  return null
}

// Норма часов для конкретного дня месяца: из графика работы по дню недели.
export function getDayNorm(row, d) {
  const dn = row && row.day_norms ? row.day_norms[d] : undefined
  if (dn !== undefined && dn !== null) return Number(dn) || 0
  return normOf(row)
}

export function normOf(row) {
  const n = Number(row && row.norm_hours)
  return n > 0 ? n : 8
}

// Эффективные часы кода для конкретного дня.
export function codeHoursForDay(codeObj, row, d, normOverride = null) {
  if (!codeObj) return { day: 0, night: 0, total: 0 }
  if (codeObj.use_schedule_hours) {
    const ov = Number(normOverride)
    const norm = row ? getDayNorm(row, d) : 8
    if (Number.isFinite(ov) && ov > 0) {
      if (norm <= 0) return { day: 0, night: ov, total: ov }
      return { day: ov, night: 0, total: ov }
    }
    if (norm <= 0) {
      const we = Number(codeObj.weekend_hours)
      const weHours = Number.isFinite(we) && we > 0 ? we : 0
      return { day: weHours, night: 0, total: weHours }
    }
    return { day: norm, night: 0, total: norm }
  }
  const day = Number(codeObj.hours_day) || 0
  const night = Number(codeObj.hours_night) || 0
  return { day, night, total: day + night }
}

// Часы для конкретного значения ячейки.
export function cellHoursForDay(timeCodes, val) {
  const s = String(val ?? '').trim()
  if (!s) return null
  const codes = Array.isArray(timeCodes) ? timeCodes : []
  const codeObj = codes.find(c => String(c.code || '').toLowerCase() === s.toLowerCase())
  if (codeObj) return null
  return rawToHours(s)
}

// Minutes-парсер значения ячейки
export function cellMinutes(timeCodes, v, row, d) {
  const s = String(v ?? '').trim().toLowerCase().replace(/,/g, '.')
  if (!s) return 0
  let m = s.match(/^(\d+)\s*ч\s*(\d+)?\s*м?$/)
  if (m) return parseInt(m[1]) * 60 + (m[2] ? parseInt(m[2]) : 0)
  m = s.match(/^(\d+)\s*м$/)
  if (m) return parseInt(m[1])
  m = s.match(/^(\d+):([0-5]\d)$/)
  if (m) return parseInt(m[1]) * 60 + parseInt(m[2])
  if (/^\d+(\.\d+)?$/.test(s)) return Math.round(parseFloat(s) * 60)
  const codes = Array.isArray(timeCodes) ? timeCodes : []
  const c = codes.find(x => String(x.code || '').toLowerCase() === s)
  if (c) {
    if (c.use_schedule_hours && row && d) return Math.round(codeHoursForDay(c, row, d).total * 60)
    return Math.round(((Number(c.hours_day) || 0) + (Number(c.hours_night) || 0)) * 60)
  }
  return 0
}

// Суммарные часы строки в формате «NчMм»
export function totalHours(timeCodes, row, daysInMonth) {
  let minutes = 0
  for (let d = 1; d <= daysInMonth; d++) {
    minutes += cellMinutes(timeCodes, row.days[d], row, d)
  }
  const hh = Math.floor(minutes / 60)
  const mm = minutes % 60
  return mm ? `${hh}ч${mm}м` : `${hh}ч`
}

// Нормализация ключа кода
export function normalizeCodeKey(v) {
  return String(v ?? '').trim().toLowerCase()
}

// Предупреждение о значениях, которых нет в справочнике
const warnedUnknownCodes = new Set()
export function warnUnknownCode(val) {
  const s = String(val ?? '').trim()
  if (!s) return
  if (warnedUnknownCodes.has(s)) return
  warnedUnknownCodes.add(s)
  console.warn(`Значение «${s}» не найдено в справочнике «Коды часов» — в итоги оно не войдёт.`)
}

// Значение ячейки за день d
function dayValue(rowDays, d) {
  if (!rowDays) return ''
  if (typeof rowDays.get === 'function' && !(d in rowDays)) {
    const v = rowDays.get(d) ?? rowDays.get(String(d))
    return v == null ? '' : String(v)
  }
  const v = rowDays[d] ?? rowDays[String(d)]
  return v == null ? '' : String(v)
}

// ГЛАВНАЯ ФУНКЦИЯ: расчёт итогов для строки сотрудника.
// Только коды из справочника. Ручной числовой ввод не используется.
export function calculateSummary(row, tabel, timeCodes) {
  const summary = {}
  summaryColumns.forEach(col => { if (col.unit !== 'manual') summary[col.key] = 0 })

  const codes = Array.isArray(timeCodes) ? timeCodes : []
  const daysInMonth = Number(tabel && tabel.days_in_month) || 31
  const rowDays = (row && row.days) || {}

  // Индекс справочника по нормализованному коду
  const codeIndex = new Map()
  const canonIndex = new Map()
  for (const c of codes) {
    const key = normalizeCodeKey(c && c.code)
    if (key && !codeIndex.has(key)) codeIndex.set(key, c)
    const ck = canonCode(c && c.code)
    if (ck && !canonIndex.has(ck)) canonIndex.set(ck, c)
  }
  const findCode = (val) => {
    const exact = codeIndex.get(normalizeCodeKey(val))
    if (exact) return exact
    return canonIndex.get(canonCode(val)) || null
  }

  for (let d = 1; d <= daysInMonth; d++) {
    const val = dayValue(rowDays, d).trim()
    if (!val) continue

    const norm = getDayNorm(row, d)
    const codeObj = findCode(val)

    if (!codeObj) {
      warnUnknownCode(val)
      continue
    }

    // Часы кода для этого дня
    const eff = codeHoursForDay(codeObj, row, d)
    const hoursDay = eff.day
    const hoursNight = eff.night
    const totalHoursE = eff.total

    // Эффективные destinations (только явные)
    const effective = effectiveDests(codeObj)
    const useExplicit = (Array.isArray(codeObj.destinations) ? codeObj.destinations.length : 0) > 0
    const hasFact = effective.includes('fact_days')
    const hasTotal = effective.includes('total_hours')
    const hasTariff = effective.includes('tariff_hours')
    const isAbsenceCode = effective.some(d => ABSENCE_DESTS.includes(d))

    // Обрабатываем все destinations, кроме total_hours/tariff_hours
    const toProcess = effective.filter(d => d !== 'total_hours' && d !== 'tariff_hours')

    for (const dest of toProcess) {
      const colDef = summaryColumns.find(c => c.key === dest)
      if (!colDef || !Object.prototype.hasOwnProperty.call(summary, dest)) continue
      if (colDef.unit === 'days') {
        if (!(dest === 'fact_days' && useExplicit)) summary[dest] += 1
      } else if (dest === 'night_hours') {
        summary[dest] += hoursNight
      } else if (dest === 'day_hours') {
        summary[dest] += hoursDay
      } else if (dest === 'overtime_hours') {
        summary[dest] += totalHoursE
      } else if (dest === 'fact_days') {
        summary[dest] += totalHoursE
      } else {
        summary[dest] += totalHoursE
      }
    }

    // Досчёт рабочих колонок (факт, итого, тариф)
    if (!isAbsenceCode && (totalHoursE > 0 || codeHasHours(codeObj))) {
      if (hasFact || hasTotal || hasTariff) summary.fact_days += 1
      if (hasTotal) summary.total_hours += totalHoursE
      if (hasTariff) summary.tariff_hours += Math.min(totalHoursE, norm > 0 ? norm : totalHoursE)
    }

    // Сверхурочные часы
    const isOvertimeCode = effective.includes('overtime_hours') || effective.includes('overtime_days')
    if (codeObj.use_schedule_hours && !isOvertimeCode && !isAbsenceCode && norm <= 0 && totalHoursE > 0) {
      summary.overtime_hours += totalHoursE
    } else if (!isAbsenceCode && totalHoursE > 0 && !isOvertimeCode && !codeObj.use_schedule_hours) {
      const ot = Math.max(0, totalHoursE - norm)
      if (ot > 0) {
        summary.overtime_hours += ot
        if (hasTariff) {
          summary.tariff_hours = Math.max(0, summary.tariff_hours - ot)
        }
      }
    }
  }

  // Сверхурочные ДНИ
  let otDaysHours = 0
  for (let d = 1; d <= daysInMonth; d++) {
    const codeObj = findCode(dayValue(rowDays, d))
    if (codeObj && effectiveDests(codeObj).includes('overtime_days')) {
      const n = getDayNorm(row, d)
      otDaysHours += n > 0 ? n : (normOf(row) > 0 ? normOf(row) : 8)
    }
  }
  summary.overtime_total = Math.round((summary.overtime_hours + otDaysHours) * 100) / 100

  // Округление
  for (const key in summary) {
    const colDef = summaryColumns.find(c => c.key === key)
    if (colDef) {
      if (colDef.unit === 'hours') {
        summary[key] = Math.round(summary[key] * 100) / 100
      } else {
        summary[key] = Math.round(summary[key])
      }
    }
  }

  // Суммированный учёт (вахта)
  const accType = row && row.accounting_type
  const mNorm = Number(tabel && tabel.month_norm_hours) || 0
  if (accType === 'summed' && mNorm > 0) {
    const ot = Math.max(0, (summary.total_hours || 0) - mNorm)
    summary.overtime_hours = ot
    summary.overtime_days = 0
    summary.overtime_total = ot
  }

  return summary
}

// ===== Вспомогательные функции для печатной формы Т-13 =====

export function getCellCode(val) {
  return val || ''
}

export function getCellDisplayValue(val, timeCodes) {
  if (!val) return ''
  const s = String(val).trim()
  if (!s) return ''
  const codes = Array.isArray(timeCodes) ? timeCodes : []
  const codeObj = codes.find(c => String(c.code || '').toLowerCase() === s.toLowerCase())
  if (codeObj) return s
  const hours = rawToHours(s)
  if (hours !== null) return fmtNum(hours)
  return s
}

export function getCellHours(val, row, d, timeCodes) {
  if (!val) return ''
  const s = String(val).trim()
  const codes = Array.isArray(timeCodes) ? timeCodes : []
  const codeObj = codes.find(c => String(c.code || '').toLowerCase() === s.toLowerCase())
  if (codeObj) {
    const eff = codeHoursForDay(codeObj, row, d)
    return eff.total > 0 ? fmtNum(eff.total) : s
  }
  return s
}

export function buildCodeColorMap(timeCodes) {
  const m = {}
  for (const c of (timeCodes || [])) {
    if (c && c.code && c.color) m[String(c.code).trim().toLowerCase()] = c.color
  }
  return m
}

export function cellColor(codeColorMap, rawValue) {
  const v = String(rawValue ?? '').trim().toLowerCase()
  return codeColorMap[v] || ''
}