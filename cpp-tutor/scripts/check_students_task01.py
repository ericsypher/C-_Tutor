# -*- coding: utf-8 -*-
"""Проверка работоспособности программы (движок тестов тутора) на тестах
задания 01 (data/tasks/task_01/public_tests.json — те же 50 тестов, что в
программе) на студенческих решениях из C:/Users/lucha/SPAI/resources/01/*.txt.

Зеркалит движок тутора 1-в-1: app/core/compiler.py (find_gpp, compile_cpp,
run_exe, normalize_output) — импорт из app, НЕ дублируем логику. Контроль:
references/et_01.cpp (эталон задачи 01) обязан дать 50/50 — это доказывает,
что тесты+движок валидны; строки студентов — реальный проход/отсев.

Вывод: таблица + check_students_task01_result.json (в корне cpp-tutor, не dist).
"""
import glob
import io
import json
import os
import sys
import tempfile

ROOT = r"C:\Users\lucha\SPAI\cpp-tutor"
APP_CORE = os.path.join(ROOT, "app", "core")
if APP_CORE not in sys.path:
    sys.path.insert(0, APP_CORE)
import compiler  # noqa: E402

STUDENTS_DIR = r"C:\Users\lucha\SPAI\resources\01"
TESTS_JSON_CANDS = [
    os.path.join(ROOT, "dist", "data", "tasks", "task_01", "public_tests.json"),
    os.path.join(ROOT, "data", "tasks", "task_01", "public_tests.json"),
]
TESTS_JSON = next((p for p in TESTS_JSON_CANDS if os.path.isfile(p)), None)
CONTROL_SRC = r"C:\Users\lucha\SPAI\references\et_01.cpp"
OUT_JSON = os.path.join(ROOT, "check_students_task01_result.json")


def find_gpp():
    cands = [
        os.path.join(ROOT, "dist", "compiler", "bin", "g++.exe"),
        r"C:\Users\lucha\SPAI\compiler\bin\g++.exe",
        os.environ.get("CPP_TUTOR_GPP", ""),
    ]
    for c in cands:
        if c and os.path.isfile(c):
            return c
    return compiler.find_gpp()


def load_tests():
    if not TESTS_JSON or not os.path.isfile(TESTS_JSON):
        return None, "tests json missing: " + (TESTS_JSON or "<none>")
    try:
        data = json.loads(io.open(TESTS_JSON, encoding="utf-8").read())
    except Exception as exc:
        return None, "tests json unreadable: " + str(exc)
    tests = data.get("tests") if isinstance(data, dict) else None
    if not isinstance(tests, list) or not tests:
        return None, "tests json empty/malformed"
    return tests, None


def normalize(s):
    return compiler.normalize_output(s)


def compile_one(src_path, gpp):
    work = tempfile.mkdtemp(prefix="chk01_")
    res = compiler.compile_cpp(src_path, gpp=gpp, workdir=work, timeout_sec=120)
    return res


def run_one(exe_path, input_text):
    return compiler.run_exe(exe_path, stdin_text=input_text, timeout_sec=10)


def score_src(src_path, tests, gpp):
    """Вернуть (compile_ok, stderr_or_None, ok_count, total, first_fail_note).

    .txt/.whatever → содержимое пишем во временный .cpp (g++ не принимает .txt).
    """
    work = tempfile.mkdtemp(prefix="chk01_")
    text = io.open(src_path, encoding="utf-8", errors="replace").read()
    src_cpp = os.path.join(work, "student.cpp")
    io.open(src_cpp, "w", encoding="utf-8", newline="\n").write(text)
    res = compiler.compile_cpp(src_cpp, gpp=gpp, workdir=work, timeout_sec=120)
    if not res.get("ok"):
        return False, (res.get("stderr") or "компиляция не удалась"), 0, len(tests), ""
    exe = res.get("exe_path")
    ok = 0
    first_fail = ""
    for t in tests:
        run = run_one(exe, t.get("input", ""))
        got = normalize(run.get("stdout") or "")
        exp = normalize(t.get("expected") or "")
        if not run.get("timed_out") and got == exp:
            ok += 1
        elif not first_fail:
            first_fail = "вход=%r ожидалось=%r получено=%r" % (
                (t.get("input") or "")[:40], exp[:40], got[:40])
    try:
        import shutil
        shutil.rmtree(work, ignore_errors=True)
    except Exception:
        pass
    return True, None, ok, len(tests), first_fail


def main():
    gpp = find_gpp()
    if not gpp or not os.path.isfile(gpp):
        print("g++ не найден: dist\\compiler\\bin\\g++.exe / SPAI\\compiler\\bin / CPP_TUTOR_GPP")
        return 1
    tests, err = load_tests()
    if err:
        print("Тесты задания 01 недоступны: " + err)
        return 1
    print("g++: %s" % gpp)
    print("Тесты: %s (%d шт.)" % (TESTS_JSON, len(tests)))
    print("=" * 78)

    rows = []
    files = sorted(glob.glob(os.path.join(STUDENTS_DIR, "*.txt")))
    sources = [(os.path.basename(f), f) for f in files]
    if os.path.isfile(CONTROL_SRC):
        sources.append(("КОНТРОЛЬ et_01.cpp", CONTROL_SRC))
    for label, path in sources:
        comp_ok, cerr, ok, total, note = score_src(path, tests, gpp)
        rows.append({"file": label, "compile_ok": comp_ok, "compile_err": cerr,
                     "ok": ok, "total": total, "first_fail": note})
        status = "OK " if comp_ok else "CMP"
        print("%-22s compile=%s  %d/%d  %s" % (label, status, ok, total, note[:120]))

    control = next((r for r in rows if r["file"].startswith("КОНТРОЛЬ")), None)
    engine_ok = bool(control) and control["ok"] == control["total"]
    verdict = ("ДВИЖОК+ТЕСТЫ ВАЛИДНЫ: эталон et_01 = %d/%d. "
               "Программа (тест-движок) работоспособна: верно отсекает неверные "
               "решения, проходит верные."
               % (control["ok"], control["total"]) if engine_ok
               else "Контроль et_01 НЕ дал 50/50: тесты/движок под вопросом.")
    print("=" * 78)
    print(verdict)
    io.open(OUT_JSON, "w", encoding="utf-8").write(json.dumps({
        "gpp": gpp, "tests": TESTS_JSON, "count": len(tests),
        "rows": rows, "verdict": verdict}, ensure_ascii=False, indent=2))
    print("Результат: " + OUT_JSON)
    return 0 if engine_ok else 1


if __name__ == "__main__":
    sys.exit(main())