import { createRouter, createWebHistory } from 'vue-router'
import Home from '../views/Home.vue'
import Employees from '../views/Employees.vue'
import Import from '../views/Import.vue'
import Turnstile from '../views/Turnstile.vue'
import TimesheetReport from '../views/TimesheetReport.vue'
import TurnstileFix from '../views/TurnstileFix.vue'
import Departments from '../views/Departments.vue'
import Schedules from '../views/Schedules.vue'
import Login from '../views/Login.vue'
import Tabels from '../views/Tabels.vue'
import TabelFill from '../views/TabelFill.vue'
import Users from '../views/Users.vue'
import HoursReport from '../views/HoursReport.vue'
import Settings from '../views/Settings.vue'
import Documents from '../views/Documents.vue'
import DismissalNotes from '../views/DismissalNotes.vue'
import AllPasses from '../views/AllPasses.vue'
import { auth } from '../auth'

const routes = [
  // Модуль «Табель»: авторизация обязательна
  { path: '/login', name: 'Login', component: Login },
  { path: '/tabels', name: 'Tabels', component: Tabels, meta: { requiresAuth: true } },
  { path: '/tabels/:id', name: 'TabelFill', component: TabelFill, meta: { requiresAuth: true } },
  { path: '/tabels/:id/print', name: 'TabelPrint', component: () => import('../views/TabelPrint.vue'), meta: { requiresAuth: true } },
  // Увольнительные записки — авторизация обязательна
  { path: '/dismissal-notes', name: 'DismissalNotes', component: DismissalNotes, meta: { requiresAuth: true } },
  { path: '/users', name: 'Users', component: Users, meta: { requiresAuth: true, requiresAdmin: true } },
  // Документы и приказы — авторизация + роль «Документы и приказы» (см. beforeEach)
  { path: '/documents', name: 'Documents', component: Documents, meta: { requiresAuth: true, requiresDocuments: true } },
  // Сводный отчёт часов — роль «Отчёт» (а также администратор/кадровик)
  { path: '/hours-report', name: 'HoursReport', component: HoursReport, meta: { requiresAuth: true, requiresReport: true } },

  { path: '/', name: 'Home', component: Home },
  { path: '/news', name: 'News', component: Home },
  { path: '/employees', name: 'Employees', component: Employees },
  // Импорт и расчёт табеля — служебные операции, только Администратор
  { path: '/import', name: 'Import', component: Import, meta: { requiresAuth: true, requiresAdmin: true } },
  { path: '/turnstile', name: 'Turnstile', component: Turnstile },
  { path: '/timesheet-report', name: 'TimesheetReport', component: TimesheetReport },
  // «Все проходы» — сырые события турникета сотрудника за месяц (сверка перед расчётом табеля)
  { path: '/all-passes', name: 'AllPasses', component: AllPasses, meta: { requiresAuth: true } },
  { path: '/turnstile-fix', name: 'TurnstileFix', component: TurnstileFix },
  { path: '/departments', name: 'Departments', component: Departments },
  { path: '/schedules', name: 'Schedules', component: Schedules },
  // Настройки предприятия — только Администратор
  { path: '/settings', name: 'Settings', component: Settings, meta: { requiresAuth: true, requiresAdmin: true } },
  { path: '/month-norms', name: 'MonthNorms', component: () => import('../views/MonthNorms.vue'), meta: { requiresAuth: true, title: 'Нормы рабочего времени' } }
]

const router = createRouter({
  history: createWebHistory(process.env.BASE_URL),
  routes
})

// Табель открывается только по числовому id (/tabels/12).
// Если в адресе не число (например /tabels/undefined из-за кэша старого бандла) —
// перенаправляем на список табелей, иначе запрос к API вернёт 422.
router.beforeEach((to) => {
  if (to.name === 'TabelFill') {
    const raw = Array.isArray(to.params.id) ? to.params.id[0] : to.params.id
    if (!/^\d+$/.test(String(raw))) {
      return { name: 'Tabels' }
    }
  }
})

// Пуская на сайт — сразу на окно авторизации модуля Табель
router.beforeEach((to) => {
  const token = localStorage.getItem('token')
  // Уже авторизованному не нужно окно входа — отправляем его туда, откуда он пришёл
  // (или на страницу из ?redirect=), либо на список табелей.
  if (to.name === 'Login' && token) {
    const redirect = typeof to.query.redirect === 'string' ? to.query.redirect : null
    if (redirect && redirect !== '/login' && !redirect.startsWith('/login?')) {
      return redirect
    }
    return { path: auth.firstAvailablePage() || '/tabels' }
  }
  if (to.meta.requiresAuth && !token) {
    // Редирект на логин с сохранением целевого пути для возврата после входа
    return { name: 'Login', query: { redirect: to.fullPath } }
  }
  // ✅ ЭТАП 9.5: жёстких проверок ролей (requiresAdmin / requiresReport / requiresDocuments)
  // больше нет — доступ к страницам определяется ИСКЛЮЧИТЕЛЬНО правами permissions
  // через auth.hasPermission(). Если у пользователя есть право на путь — он проходит,
  // если нет — умный редирект на первую доступную страницу.
  if (auth.isAuthenticated && auth.user && to.name !== 'Login') {
    // Вложенные маршруты наследуют право родительской вкладки (/tabels/12 -> /tabels)
    const pagePath = to.path.startsWith('/tabels/') ? '/tabels' : to.path
    if (!auth.hasPermission(pagePath)) {
      // ✅ УМНЫЙ РЕДИРЕКТ: на первую доступную страницу из прав.
      // Защита от «пинг-понга»: если целевая страница тоже недоступна — оставляем на месте,
      // чтобы переход не зациклился и спиннер не завис.
      const candidates = [
        ...(Array.isArray(auth.user.permissions)
          ? auth.user.permissions.filter(p => typeof p === 'string' && p !== '/login')
          : []),
        '/',
        '/tabels'
      ]
      const target = candidates.find(p => auth.hasPermission(p))
      if (!target || target === to.path) return true
      return target
    }
  }
  if (to.name === 'Home' && !token) {
    return { name: 'Login', query: { redirect: to.fullPath } }
  }
  return true
})

export default router
