# -*- coding: utf-8 -*-
"""gen_tasks.py — повторяемый процесс cpp-tutor: открытые задачи из SPAI.

Генерирует/обновляет cpp-tutor/tasks/task_NN/:
  task.md           — копия SPAI/problems/problem_NN/problem.txt + источник;
  public_tests.json — 50 пар MM.in/MM.out из SPAI/tests/problem_NN
                      (золотые expected от эталонов SPAI; содержимое как есть:
                       многострочный вход задачи 04 сохраняется как есть).

Правило из agents.md (SPAI): значения во всех тестах <= 1e9 — проверка печатается
(WARN, не фейл: обманываем только информацией). Задача 10 — входы из цифр
(в тестах SPAI уже только 1-5; эталон et_10 — брутфорс до «111…1»).

Запуск: python scripts/gen_tasks.py   (из cpp-tutor/ или любым путём)
"""

import glob
import json
import os
import re

SPAI_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "SPAI") if os.path.isdir(os.path.join(os.path.dirname(
                             os.path.dirname(os.path.abspath(__file__))), "SPAI")) else None
if SPAI_ROOT is None:
    SPAI_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cand = os.path.join(SPAI_ROOT, "problems")
    if not os.path.isdir(cand):
        SPAI_ROOT = os.path.dirname(SPAI_ROOT)

TASKS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                         "tasks")


def read_raw(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        return f.read()


def write_text(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def main():
    print("gen_tasks: SPAI_ROOT=" + SPAI_ROOT)
    for nn in ["01", "02", "03", "04", "05", "06", "07", "08", "09", "10"]:
        prob_dir = os.path.join(SPAI_ROOT, "problems", "problem_" + nn)
        cond_src = os.path.join(prob_dir, "problem.txt")
        in_dir = os.path.join(SPAI_ROOT, "tests", "problem_" + nn)
        out_dir = in_dir
        ref_cpp = os.path.join(SPAI_ROOT, "references", "et_" + nn + ".cpp")

        if not os.path.isfile(cond_src):
            print(nn, "SKIP: нет problem.txt")
            continue
        if not os.path.isfile(ref_cpp):
            print(nn, "SKIP: нет references/et_%s.cpp" % nn)
            continue

        text = read_raw(cond_src)
        task_md = ("# Задача %s\n\n" % nn) + text.rstrip() + "\n\n---\n\n" + (
            "**Источник (временный демонстрационный пример проекта SPAI; заменить "
            "материалами курса перед поставкой студентам — раздел 5 инструкции "
            "C++ Tutor):** `SPAI/problems/problem_%s/problem.txt`.\n" % nn)
        write_text(os.path.join(TASKS_DIR, "task_" + nn, "task.md"), task_md)

        ins = sorted(glob.glob(os.path.join(in_dir, "*.in")))
        pairs = []
        for p in ins:
            name = os.path.basename(p)[:-3]  # MM.in -> MM
            out_p = os.path.join(out_dir, name + ".out")
            if not os.path.isfile(out_p):
                print(nn, "WARN: нет пары для", name)
                continue
            inp = read_raw(p)
            exp = read_raw(out_p)
            pairs.append({"name": name, "input": inp, "expected": exp})
        write_text(os.path.join(TASKS_DIR, "task_" + nn, "public_tests.json"),
                   json.dumps({"task": "task_%s" % nn, "count": len(pairs),
                               "tests": pairs}, ensure_ascii=False))

        # Value-cap: все числа (int) <= 1e9 по модулю? (agents.md)
        import math
        big = 0
        for t in pairs:
            for m in re.findall(r"-?\d+", t["input"] + t["expected"]):
                try:
                    v = int(m)
                except ValueError:
                    continue
                if abs(v) > 1000000000:
                    big += 1
        digits10 = None
        if nn == "10":
            digit_chars = [c for c in "".join(t["input"] for t in pairs) if c.isdigit()]
            digits10 = (len(digit_chars) > 0
                        and all(c in "12345" for c in digit_chars))
        print("%s: pairs=%d ref=%s big_values=%s task10_digits_in_1_5=%s"
              % (nn, len(pairs), os.path.isfile(ref_cpp), big,
                 digits10 if nn == "10" else "-"))


if __name__ == "__main__":
    main()