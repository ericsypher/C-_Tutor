# -*- coding: utf-8 -*-
import io

P = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
lines = io.open(P, encoding="utf-8").read().splitlines(keepends=True)

# Find the block to replace: from '        elif choice == "3":' (settings dialog)
# up to the '            print("Неверный пункт. Введите 0-4.")' line before blank def.
start = None
end = None
for i, ln in enumerate(lines):
    if ln.strip() == 'elif choice == "3":' and start is None:
        # ensure it's the settings dialog (has preceding 'choice == "2"' branch nearby)
        start = i
    if start is not None and 'print("Неверный пункт. Введите 0-4.")' in ln:
        end = i + 1
        break

if start is None or end is None:
    print("anchor not found", start, end)
    raise SystemExit(1)

new_block = [
    '        elif choice == "3":\n',
    '            url = input("Базовый URL (http(s)://...; Enter — не менять): ").strip()\n',
    '            if url:\n',
    '                ok, msg = ai_adapter.validate_settings({"base_url": url})\n',
    '                print(msg)\n',
    '                if ok:\n',
    '                    st["base_url"] = url\n',
    '            else:\n',
    '                print("Базовый URL не изменён.")\n',
    '        elif choice == "4":\n',
    '            print("Строки заголовков авторизации, по одной на строку; <key> подставится из ключа в памяти.")\n',
    '            print("Пример (НЕ подтверждён как формат Cloud.ru): Authorization: Bearer <key>")\n',
    '            tpl = input("Шаблон (Enter — пусто, авторизации нет): ").strip()\n',
    '            st["auth_template"] = tpl\n',
    '            print("Шаблон авторизации сохранён в памяти процесса (в файлы/логи не пишется).")\n',
    '        elif choice == "5":\n',
    '            print("Провайдер: " + st["provider"])\n',
    '            print("Базовый URL: " + (st["base_url"] or "(не задан)"))\n',
    '            print("Модель: " + (st["model"] or "(не задана)"))\n',
    '            print("Шаблон авторизации: " + (st["auth_template"] or "(пусто — авторизации нет)"))\n',
    '            print("Ключ: " + mask_key(st.get("api_key")))\n',
    '        elif choice == "6":\n',
    '            do_check_connection(state)\n',
    '        elif choice in ("0", ""):\n',
    '            return\n',
    '        else:\n',
    '            print("Неверный пункт. Введите 0-6.")\n',
]

out = lines[:start] + new_block + lines[end:]
io.open(P, "w", encoding="utf-8", newline="\r\n").write("".join(out))
print("handlers patched:", start, end)
