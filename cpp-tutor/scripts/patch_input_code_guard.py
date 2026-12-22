# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
lines = io.open(p, encoding="utf-8").read().splitlines(keepends=True)

# 1) удалить лишний «    try:» перед строкой ввода choice (строка 473 в текущем файле)
out = []
removed_try = False
for ln in lines:
    if (not removed_try and ln == "    try:\n"
            and out and out[-1].rstrip() == "        return False"
            and 'except Exception as exc:' in out[-2]):
        # предыдущий блок уже имеет except — не дублируем try здесь
        removed_try = True
        continue
    out.append(ln)
print("removed stray try:", removed_try)
lines = out

# 2) обернуть остаток input_code (choice → final return) в try/except:
#    найти «    if from_file is None:» — в текущем файле это строка «        if ...»?
#    Реальный якорь после code_text-блока: строка с input выбора.
anchor = '        choice = input("Введите 1 — вставить код в окно, 2 — указать путь к файлу .cpp: ").strip()\n'
idx_choice = None
for i, ln in enumerate(lines):
    if ln == anchor:
        idx_choice = i
        break
assert idx_choice is not None, "choice anchor missing"
# вставить try с правильным отступом перед choice-блоком (всё тело — 8 пробелов)
lines.insert(idx_choice, "    try:\n")

# закрывающий except перед «def do_compile(state):»
end_marker = "def do_compile(state):\n"
idx_end = None
for i, ln in enumerate(lines):
    if ln == end_marker:
        idx_end = i
        break
assert idx_end is not None, "do_compile anchor missing"
except_block = [
    "    except Exception as exc:\n",
    '        print("Ошибка при вводе кода: " + str(exc))\n',
    "        return False\n",
    "\n",
    "\n",
]
lines[idx_end:idx_end] = except_block

io.open(p, "w", encoding="utf-8", newline="\r\n").write("".join(lines))
print("input_code try/except guard installed")