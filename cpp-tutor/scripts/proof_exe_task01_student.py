# -*- coding: utf-8 -*-
"""Живой прогон dist\cpp_tutor.exe (меню) на студенческом решении задачи 01:
8 -> 01 -> 2 -> 2 <resources\01\017.txt> -> 3 (компиляция) -> 4 (50 тестов) -> 0.
Показывает, что сама ПРОГРАММА (не только скрипт-движок) проходит тесты
задания 01 на верном решении студента и не закрывается принудительно.
"""
import io
import subprocess
import sys

EXE = r"C:\Users\lucha\SPAI\cpp-tutor\dist\cpp_tutor.exe"
STUDENT = r"C:\Users\lucha\SPAI\resources\01\017.txt"
OUT_TXT = r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_task01_student_out.txt"
RES_TXT = r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_task01_student_result.txt"

inp = "8\n01\n2\n2\n%s\n3\n4\n0\n" % STUDENT
p = subprocess.run([EXE], input=inp, capture_output=True, text=True,
                   encoding="utf-8", errors="backslashreplace",
                   cwd=r"C:\Users\lucha\SPAI\cpp-tutor\dist", timeout=90)
out = p.stdout or ""
err = p.stderr or ""
io.open(OUT_TXT, "w", encoding="utf-8").write(out)
lines = [l for l in out.splitlines() if l.strip()]
res = io.open(RES_TXT, "w", encoding="utf-8")
res.write("EXE_TASK01_STUDENT_RC=%d\n" % p.returncode)
res.write("ERR_EMPTY=%s\n" % (err.strip() == ""))
res.write("CHOICE_MENU=%s\n" % ("Выберите пункт меню" in out))
res.write("CODE_SAVED=%s\n" % ("Код сохранён" in out))
res.write("COMPILE_OK=%s\n" % ("Компиляция успешна" in out))
res.write("TOTAL_50=%s\n" % ("из 50 тестов" in out))
import re
m = re.search(r"Итог: (\d+) из 50 тестов", out)
res.write("TESTS_SUMMARY=%s\n" % (m.group(0) if m else "нет строки «Итог: N из 50»"))
res.write("GOODBYE=%s\n" % ("До свидания" in out))
res.write("LINES=%d\n" % len(lines))
res.write("SEPS=%d\n" % sum(1 for l in out.splitlines() if len(l) >= 60 and set(l) == {"="}))
res.close()
print("rc=%d err_empty=%s summary=%s lines=%d seps=%d" % (
    p.returncode, err.strip() == "", m.group(0) if m else "нет", len(lines),
    sum(1 for l in out.splitlines() if len(l) >= 60 and set(l) == {"="})))