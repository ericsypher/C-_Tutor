# -*- coding: utf-8 -*-
"""Patch main.py settings dialog: add base_url/auth_template inputs (item 7).
Preserves CRLF. Idempotent-ish: re-running skips if markers absent.
"""
import io

P = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
s = io.open(P, encoding="utf-8").read()

old_def = ('st = state.setdefault("settings", {"provider": PROVIDER_INFO,\n'
           '                                       "base_url": "", "model": "", "api_key": None})')
new_def = ('st = state.setdefault("settings", {"provider": PROVIDER_INFO,\n'
           '                                       "base_url": "", "auth_template": "", "model": "", "api_key": None})')
if old_def in s:
    s = s.replace(old_def, new_def, 1)
    print("def patched")
else:
    print("def: unchanged (already?)")

old_menu = ('        print("Настройка подключения к ИИ:")\n'
            '        print("Провайдер: " + st["provider"])\n'
            '        print("  1 — ввести API-ключ (ввод скрытый, в память; в файлы/логи не пишется)")\n'
            '        print("  2 — название модели (ручное поле; список не подтверждён документацией)")\n'
            '        print("  3 — показать текущие настройки (ключ не выводится)")\n'
            '        print("  4 — проверить подключение (реальный запрос — только после документации)")\n'
            '        print("  0 — назад в главное меню")\n'
            '        choice = input("Выберите пункт (0-4): ").strip()')
new_menu = ('        print("Настройка подключения к ИИ:")\n'
            '        print("Провайдер: " + st["provider"])\n'
            '        print("  1 — ввести API-ключ (ввод скрытый, в память; в файлы/логи не пишется)")\n'
            '        print("  2 — название модели (ручное поле; список не подтверждён документацией)")\n'
            '        print("  3 — базовый URL (http(s)://...; из официальной документации провайдера)")\n'
            '        print("  4 — шаблон авторизации (строки «Заголовок: значение», <key>=ключ в памяти;")\n'
            '        print("      пример: Authorization: Bearer <key> — ПРИМЕР, не факт про Cloud.ru)")\n'
            '        print("  5 — показать текущие настройки (ключ не выводится)")\n'
            '        print("  6 — проверить подключение (реальный запрос — только если введён URL)")\n'
            '        print("  0 — назад в главное меню")\n'
            '        choice = input("Выберите пункт (0-6): ").strip()')
print("menu found:", old_menu in s)
if old_menu in s:
    s = s.replace(old_menu, new_menu, 1)

old_handlers = ('        elif choice == "3":\n'
                '            print("Провайдер: " + st["provider"])\n'
                '            print("Базовый URL: " + (st["base_url"] or "(не задан)"))\n'
                '            print("Модель: " + (st["model"] or "(не задана)"))\n'
                '            print("API-ключ: " + mask_key(st.get("api_key")))\n'
                '        elif choice == "4":\n'
                '            do_check_connection(state)\n'
                '        elif choice in ("0", ""):\n'
                '            return\n'
                '        else:\n'
                '            print("Неверный пункт. Введите 0-4.")')
new_handlers = ('        elif choice == "3":\n'
                '            url = input("Базовый URL (http(s)://...; Enter — не менять): ").strip()\n'
                '            if url:\n'
                '                ok, msg = ai_adapter.validate_settings({"base_url": url})\n'
                '                print(msg)\n'
                '                if ok:\n'
                '                    st["base_url"] = url\n'
                '            else:\n'
                '                print("Базовый URL не изменён.")\n'
                '        elif choice == "4":\n'
                '            print("Строки заголовков авторизации, по одной на строку; <key> подставится из ключа в памяти.")\n'
                '            print("Пример (НЕ подтверждён как формат Cloud.ru): Authorization: Bearer <key>")\n'
                '            tpl = input("Шаблон (Enter — пусто, авторизации нет): ").strip()\n'
                '            st["auth_template"] = tpl\n'
                '            print("Шаблон авторизации сохранён в памяти процесса (в файлы/логи не пишется).")\n'
                '        elif choice == "5":\n'
                '            print("Провайдер: " + st["provider"])\n'
                '            print("Базовый URL: " + (st["base_url"] or "(не задан)"))\n'
                '            print("Модель: " + (st["model"] or "(не задана)"))\n'
                '            print("Шаблон авторизации: " + (st["auth_template"] or "(пусто — авторизации нет)"))\n'
                '            print("Ключ: " + mask_key(st.get("api_key")))\n'
                '        elif choice == "6":\n'
                '            do_check_connection(state)\n'
                '        elif choice in ("0", ""):\n'
                '            return\n'
                '        else:\n'
                '            print("Неверный пункт. Введите 0-6.")')
print("handlers found:", old_handlers in s)
if old_handlers in s:
    s = s.replace(old_handlers, new_handlers, 1)

io.open(P, "w", encoding="utf-8", newline="\r\n").write(s)
print("WRITE_OK")
