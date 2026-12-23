"""core/compiler.py — поиск g++, компиляция и запуск студенческого кода.

Правила (раздел 8 инструкции C++ Tutor):
- только явный запуск по действию пользователя (этот модуль ничего не запускает
  сам по себе — его вызывает main.py по пункту меню);
- отдельная временная папка на каждый запуск (tempfile.mkdtemp, НЕ папка
  проекта и не папка настроек/ключей);
- тайм-аут запуска и ограничение объёма вывода;
- корректное завершение зависшего процесса (subprocess.run с timeout убивает его);
- секреты в дочерние процессы не передаются (передаём только stdin-текст);
- это НЕ песочница и НЕ изоляция — только тайм-аут + отдельная папка.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile

_HERE = os.path.abspath(__file__)
# app/core/compiler.py -> .../SPAI/cpp-tutor/app/core/compiler.py
SPAI_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(_HERE))))
# app/core/compiler.py -> cpp-tutor (каталог поставки/исходников)
SUPPLY_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(_HERE)))

DEFAULT_GPP_REL = os.path.join(SPAI_ROOT, "compiler", "bin", "g++.exe")
DEFAULT_TIMEOUT_SEC = 10
MAX_OUTPUT_BYTES = 64 * 1024

# Пробник утечек памяти (C++ студенческий код, Этап «проверки»). Считает только
# new/new[] против delete/delete[] (malloc/free не ловит — честно в сообщении).
# Печатает СТРОГО в stderr ("MEMLEAK:N", N — разница счётчиков на выходе), stdout
# не трогает: сравнение открытых тестов (normalize_output по stdout) не страдает.
# static LeakProbe печатает в деструкторе (нормальный exit/return main); жёсткий
# _exit/падение — не печатает (честно: «не накрыто», не врёт про отсутствие утечки).
LEAK_PROBE_CPP = r"""#include <cstdio>
#include <cstdlib>
#include <cstddef>
#include <new>
static long long new_count = 0;
static long long delete_count = 0;
void* operator new(std::size_t sz) { ++new_count; return std::malloc(sz); }
void* operator new[](std::size_t sz) { ++new_count; return std::malloc(sz); }
void operator delete(void* p) noexcept { if (p) { ++delete_count; std::free(p); } }
void operator delete[](void* p) noexcept { if (p) { ++delete_count; std::free(p); } }
void operator delete(void* p, std::size_t) noexcept { if (p) { ++delete_count; std::free(p); } }
void operator delete[](void* p, std::size_t) noexcept { if (p) { ++delete_count; std::free(p); } }
struct LeakProbe { ~LeakProbe() { std::fprintf(stderr, "MEMLEAK:%lld\n", new_count - delete_count); } };
static LeakProbe leak_probe;"""


def find_gpp():
    """Вернуть путь к g++ или None. Порядок (раздел 8 + Этап 6):

    1. CPP_TUTOR_GPP (явное переопределение — студент/преподаватель);
    2. компилятор переносимой поставки: <каталог exe>/compiler/bin/g++.exe
       и <каталог exe>/../compiler/bin/g++.exe — запуск dist cpp_tutor.exe
       из его папки находит свой g++ без переменной окружения;
    3. дефолт SPAI: SPAI/compiler/bin/g++.exe (машина преподавателя);
    4. cwd/compiler/bin/g++.exe (запуск из другой рабочей папки);
    5. g++ в PATH (установленный у студента компилятор).
    """
    env = os.environ.get("CPP_TUTOR_GPP", "").strip()
    if env:
        return env
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv else ""
    cwd = os.getcwd()
    candidates = [
        os.path.join(exe_dir, "compiler", "bin", "g++.exe"),
        os.path.join(exe_dir, "..", "compiler", "bin", "g++.exe"),
        DEFAULT_GPP_REL,
        os.path.join(cwd, "compiler", "bin", "g++.exe"),
        os.path.join(SUPPLY_ROOT, "compiler", "bin", "g++.exe"),
    ]
    for cand in candidates:
        if cand and os.path.isfile(cand):
            return cand
    return shutil.which("g++")


def _truncate_text(text, limit=MAX_OUTPUT_BYTES, note="...(вывод обрезан, предел %d КБ)"):
    """Ограничить объём вывода (Этап 5): хвост с заметкой, без падения."""
    text = text or ""
    if len(text) <= limit:
        return text
    return text[:limit] + "\n" + note % (limit // 1024)


def normalize_output(s):
    """Нормализация краёв вывода — как в scripts/verify_tests.ps1:
    справа срезать \\r\\n\\t пробелы, слева TrimStart (все ведущие пробелы)."""
    if s is None:
        return ""
    s = re.sub(r"[\r\n\t ]+$", "", s)
    return s.lstrip()


def compile_cpp(src_path, gpp=None, workdir=None, timeout_sec=120, leak_check=False):
    """Скомпилировать src_path в workdir (mkdtemp, если не задан).

    Возвращает dict: ok, exe_path, workdir, gpp, stderr, timed_out, truncated,
    memleak_probe (bool — подключён ли пробник утечек).
    workdir НЕ удаляется здесь — удаляет вызывающий (cleanup_workdir).
    Этап 5: вывод компилятора ограничен (MAX_OUTPUT_BYTES) — огромный каскад
    ошибок компиляции не заваливает терминал без предела.
    Пробник утечек (leak_check=True): LEAK_PROBE_CPP собирается ПЕРВЫМ в списке
    источников (один TU с operator new/delete), студенческий файл — вторым.
    """
    gpp = gpp or find_gpp()
    result = {"ok": False, "exe_path": None, "workdir": None,
              "gpp": gpp, "stderr": "", "timed_out": False, "truncated": False,
              "memleak_probe": False}
    if not gpp or not os.path.isfile(gpp):
        result["stderr"] = ("Компилятор g++ не найден. Путь по умолчанию: "
                            r"compiler\bin\g++.exe (в комплекте SPAI). "
                            "Можно указать свой: переменная CPP_TUTOR_GPP.")
        return result
    if not os.path.isfile(src_path):
        result["stderr"] = "Файл с кодом не найден: " + src_path
        return result
    if workdir is None:
        workdir = tempfile.mkdtemp(prefix="cpp_tutor_run_")
    result["workdir"] = workdir
    exe_path = os.path.join(workdir, "student.exe")
    try:
        sources = [src_path]
        if leak_check:
            probe_path = os.path.join(workdir, "_leakprobe.cpp")
            with open(probe_path, "w", encoding="utf-8", newline="\n") as f:
                f.write(LEAK_PROBE_CPP)
            sources = [probe_path, src_path]
            result["memleak_probe"] = True
        proc = subprocess.run(
            [gpp, "-std=c++17", "-O2", "-o", exe_path] + sources,
            capture_output=True, text=True, timeout=timeout_sec,
        )
        raw = (proc.stderr or "") + (proc.stdout or "")
        if len(raw) > MAX_OUTPUT_BYTES:
            result["truncated"] = True
            raw = _truncate_text(raw, MAX_OUTPUT_BYTES)
        result["stderr"] = raw
        if proc.returncode == 0 and os.path.isfile(exe_path):
            result["ok"] = True
            result["exe_path"] = exe_path
        else:
            result["stderr"] = ("Компиляция завершилась с кодом "
                                + str(proc.returncode) + ".\n" + result["stderr"]).strip()
    except subprocess.TimeoutExpired:
        result["timed_out"] = True
        result["stderr"] = ("Компиляция не завершилась за %d секунд." % timeout_sec)
    except OSError as exc:
        result["stderr"] = "Не удалось запустить компилятор: " + str(exc)
    return result


def run_exe(exe_path, stdin_text="", timeout_sec=DEFAULT_TIMEOUT_SEC,
            max_output=MAX_OUTPUT_BYTES):
    """Запустить скомпилированную программу один раз с stdin-текстом.

    Возвращает dict: timed_out, returncode, stdout (обрезана до max_output),
    stderr, truncated.
    """
    result = {"timed_out": False, "returncode": None,
              "stdout": "", "stderr": "", "truncated": False}
    try:
        proc = subprocess.run(
            [exe_path], input=stdin_text or "", capture_output=True,
            text=True, timeout=timeout_sec,
        )
        result["returncode"] = proc.returncode
        out = proc.stdout or ""
        err = proc.stderr or ""
    except subprocess.TimeoutExpired:
        result["timed_out"] = True
        out = ""
        err = "Программа не завершилась за %d секунд (возможно, зависла)." % timeout_sec
    except OSError as exc:
        result["returncode"] = -1
        err = "Не удалось запустить программу: " + str(exc)
        out = ""
    if len(out) > max_output:
        result["truncated"] = True
        out = out[:max_output] + "\n...(вывод обрезан, предел %d КБ)" % (max_output // 1024)
    if len(err) > max_output:
        result["truncated"] = True
        err = err[:max_output] + "\n...(вывод обрезан)"
    result["stdout"] = out
    result["stderr"] = err
    return result


def cleanup_workdir(workdir):
    if workdir and os.path.isdir(workdir):
        shutil.rmtree(workdir, ignore_errors=True)


def load_tests_json(path):
    """Загрузить public_tests.json (UTF-8 with BOM — устойчивость, Этап 5).

    Возвращает (список тестов, ошибка).
    """
    import json
    if not os.path.isfile(path):
        return None, "Файл тестов не найден: " + path
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        tests = data.get("tests") if isinstance(data, dict) else data
        if not isinstance(tests, list):
            return None, "В файле тестов нет списка tests."
        return tests, ""
    except (OSError, ValueError) as exc:
        return None, "Не удалось прочитать файл тестов: " + str(exc)