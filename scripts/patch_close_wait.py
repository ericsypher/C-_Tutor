# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
lines = io.open(p, encoding="utf-8").read().splitlines(keepends=True)
out = []
changed = {"helper": False, "loop": False, "input_code_guard": False}

# --- 1) helper _close_wait: вставить после «import tempfile» (после PROVIDER_INFO блока) ---
import_done = False
for ln in lines:
    out.append(ln)
    if ln.rstrip() == "import tempfile" and not import_done:
        import_done = True
        helper = [
            "\n",
            "_CLOSE_TIMEOUT_SEC = 60\n",
            "\n",
            "\n",
            "def close_wait(seconds=_CLOSE_TIMEOUT_SEC):\n",
            '    """Обратный отсчёт при вынужденном закрытии: окно ждёт до 60 с (Enter — раньше).\n',
            "\n",
            "    Даёт студенту время прочитать сообщение об ошибке/«Ввод прерван»,\n",
            "    прежде чем консоль закроется (раздел 5: без падения, понятно).\n",
            "    Windows: msvcrt; без неё — time.sleep, Enter не пропускает.\n",
            '    """\n',
            "    msg = («Программа остановлена. Окно закроется через %d секунд \"\n",
            "           \"(Enter — закрыть раньше).\" % int(seconds))\n",
            "    try:\n",
            "        print(msg)\n",
            "    except Exception:\n",
            "        pass\n",
            "    import time\n",
            "    try:\n",
            "        import msvcrt\n",
            "    except Exception:\n",
            "        msvcrt = None\n",
            '    waited = 0\n',
            "    while waited < int(seconds):\n",
            "        if msvcrt is not None:\n",
            "            try:\n",
            "                if msvcrt.kbhit():\n",
            "                    ch = msvcrt.getwch()\n",
            "                    if ch in (\"\\r\", \"\\n\", \" \", \"q\", \"x\"):\n",
            "                        return\n",
            "            except Exception:\n",
            "                pass\n",
            "        try:\n",
            "            time.sleep(1)\n",
            "        except Exception:\n",
            "            return\n",
            "        waited += 1\n",
            "\n",
        ]
        out.extend(helper)
        changed["helper"] = True
        break
lines = out

# --- 2) input_code: обернуть тело (после code_text-блока, с «    code = \"\"») в try/except ---
out = []
in_guard = False
covered = False
for i, ln in enumerate(lines):
    if not covered and ln.rstrip() == '    code = ""' and i > 0 and 'except Exception as exc:' not in lines[i - 1]:
        out.append("    try:\n")
        out.append(ln)
        covered = True
        changed["input_code_guard"] = True
        continue
    out.append(ln)
lines = out

# закрывающий except перед «def do_compile(state):»
out = []
for ln in lines:
    if ln.rstrip() == "def do_compile(state):" and changed["input_code_guard"]:
        out.append("    except Exception as exc:\n")
        out.append('        print("Ошибка при вводе кода: " + str(exc))\n')
        out.append("        return False\n")
        out.append("\n")
        out.append("\n")
        out.append(ln)
        changed["input_code_guard"] = "closed"
        continue
    out.append(ln)
lines = out

# --- 3) main loop: EOFError/KeyboardInterrupt → close_wait; верхний guard → close_wait+exit ---
out = []
in_main_loop = False
for ln in lines:
    out.append(ln)
    if ln.rstrip() == 'print("МЕНЮ (интерактивный режим). Для автопроверки: --selfcheck / --selfcheck3 / --demo.")':
        in_main_loop = True
    if in_main_loop and ln.rstrip().startswith("except EOFError:") and 'close_wait' not in "".join(out[-6:]):
        # заменить следующие строки в already-appended buffer нельзя — помечаем и правим ниже
        pass

# Проще второй проход: найти блок except EOFError / KeyboardInterrupt и вставить close_wait + sys.exit
out = []
src = lines
i = 0
n = len(src)
loop_patched = False
while i < n:
    ln = src[i]
    out.append(ln)
    if (not loop_patched and ln.rstrip() == "except EOFError:"):
        # собрать до следующего `except` / конца while
        j = i + 1
        block = []
        while j < n and not src[j].rstrip().startswith("except ") and src[j].rstrip() != "":
            block.append(src[j])
            j += 1
        # блок заканчивается на строке с break? собрать аккуратно: вставим close_wait+exit(0) ПОСЛЕ последней строки блока
        # вставим сразу за блоком (перед пустой строкой/следующим except)
        # печатаем прежний текст (print("\nВвод прерван.")) уже внутри блока — оставляем
        # после блока:
        insert_at = j
        new_tail = [
            "            close_wait(60)\n",
            "            sys.exit(0)\n",
        ]
        # аккуратно: блок был скопирован; теперь пропустим его хвост и вставим new_tail
        out = out[:0] if False else out
        lines_after = src[i + len(block) + 1:]
        rebuilt = src[: i + 1] + block + new_tail + lines_after
        # записать в файл целиком и выйти
        io.open(p, "w", encoding="utf-8", newline="\r\n").write("".join(rebuilt))
        print("main-loop EOF guard: inserted close_wait+exit after except EOFError block")
        raise SystemExit(0)
    i += 1
print("EOF-guard: anchor not found (may be already patched)")