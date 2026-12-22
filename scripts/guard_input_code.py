# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
s = io.open(p, encoding="utf-8").read()

anchor_start = "    if from_file is None:\n"
anchor_end = "def do_compile(state):\n"

if anchor_start in s and "except Exception as exc:\n        print(\"Ошибка при вводе кода: \" + str(exc))\n        return False\n" not in s:
    head, tail = s.split(anchor_start, 1)
    s = head + "    try:\n" + anchor_start + tail
    if anchor_end in s:
        a, b = s.split(anchor_end, 1)
        s = a + ("    except Exception as exc:\n"
                  '        print("Ошибка при вводе кода: " + str(exc))\n'
                  "        return False\n\n\n") + anchor_end + b
    io.open(p, "w", encoding="utf-8", newline="\r\n").write(s)
    print("input_code remainder guarded")
elif anchor_start not in s:
    print("WARN: anchor_start missing")
else:
    print("already guarded")