# -*- coding: utf-8 -*-
"""run_exe_checks.py — прогон собранного cpp_tutor.exe (Этап 6) тремя флагами.

Запуск: python scripts/run_exe_checks.py   (из cpp-tutor/)
Пишет dist/exe_selfcheck_out.txt, dist/exe_selfcheck3_out.txt, dist/exe_demo_out.txt
и err-файлы рядом; печатает RC и хвосты. Кодировка вывода exe — UTF-8 (Этап 5).
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIST = os.path.join(ROOT, "dist")
EXE = os.path.join(DIST, "cpp_tutor.exe")

if __name__ == "__main__":
    # Этап 6: НЕ задаём CPP_TUTOR_GPP — exe должен сам найти свой
    # dist\compiler\bin\g++.exe (честная имитация машины студента).
    os.environ.pop("CPP_TUTOR_GPP", None)
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    checks = ["--selfcheck", "--selfcheck3", "--demo"]
    for arg in checks:
        tag = arg.lstrip("-").upper()
        out_f = os.path.join(DIST, "exe_%s_out.txt" % tag)
        err_f = os.path.join(DIST, "exe_%s_err.txt" % tag)
        try:
            p = subprocess.run([EXE, arg], capture_output=True, text=True,
                               cwd=DIST, timeout=70, encoding="utf-8",
                               errors="backslashreplace")
            rc = p.returncode
            out, err = p.stdout, p.stderr
        except subprocess.TimeoutExpired:
            rc = -1
            out = ""
            err = "TIMEOUT 70s (before fix: 240s forced-kill on close-wait)"
        with open(out_f, "w", encoding="utf-8") as f:
            f.write(out)
        with open(err_f, "w", encoding="utf-8") as f:
            f.write(err)
        print("EXE_%s_RC=%s out_lines=%d err_lines=%d" % (tag, rc, out.count("\n"), err.count("\n")))
        print("  OUT_last: " + (out.strip().split("\n")[-1:][0] if out.strip() else "(пусто)")[:160])
        if err.strip():
            print("  ERR_last: " + err.strip().split("\n")[-1][:160])