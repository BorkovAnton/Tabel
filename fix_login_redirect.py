# === Правка 1: auth.js — firstAvailablePage() ===
with open('frontend/src/auth.js', 'r', encoding='utf-8') as f:
    auth_content = f.read()

# Заменяем '/tabels' на '/' в firstAvailablePage
auth_content = auth_content.replace(
    "if (this.user.role === 'admin') return '/tabels'",
    "if (this.user.role === 'admin') return '/'"
)
auth_content = auth_content.replace(
    "return '/tabels'\n    }\n    // Пустые permissions",
    "return '/'\n    }\n    // Пустые permissions"
)
# Также меняем fallback в конце метода
auth_content = auth_content.replace(
    "if (perms.includes('/')) return '/tabels'",
    "if (perms.includes('/')) return '/'"
)
auth_content = auth_content.replace(
    "return perms.find(p => typeof p === 'string' && p !== '/login') || '/tabels'",
    "return perms.find(p => typeof p === 'string' && p !== '/login') || '/'"
)

with open('frontend/src/auth.js', 'w', encoding='utf-8') as f:
    f.write(auth_content)
print("✅ auth.js: firstAvailablePage() теперь возвращает '/'")

# === Правка 2: router/index.js — редирект после логина ===
with open('frontend/src/router/index.js', 'r', encoding='utf-8') as f:
    router_content = f.read()

# Заменяем редирект на Home вместо Tabels
router_content = router_content.replace(
    "return { name: 'Tabels' }",
    "return { name: 'Home' }"
)

with open('frontend/src/router/index.js', 'w', encoding='utf-8') as f:
    f.write(router_content)
print("✅ router/index.js: редирект после логина → Home (/)")

print("\n🎉 Готово! Обнови страницу в браузере (Ctrl+Shift+R) и проверь:")
print("1. Выйди из системы (кнопка 'Выйти')")
print("2. Войди заново")
print("3. Должен попасть на страницу 'Новости' (/)")