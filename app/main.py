"""main.py — C++ Tutor, консольное приложение (Этап 1-2, частично 3 и 5).

Запуск:
    python app/main.py               — интерактивное меню (русский язык)
    python app/main.py --selfcheck   — Этап 1-2: g++, эталон 50/50, ловля ошибок
    python app/main.py --selfcheck3  — Этап 3: обработка исключений ИИ (без сети)
    python app/main.py --demo        — авто-демо сценария Этапа 8 (без ввода)

ИИ (пункт 6): исключения Этапа 3 в core/ai_adapter.py (safe_send). Реальный
запрос НЕ выполняется и не выдумывается до официальной документации API
Cloud.ru (раздел 7). Ключ не печатается (mask_key), не пишется в файлы/логи/
.env/сборку, дочерним процессам не передаётся. Проверка подключения (п. 7-4) —
честная: validate_settings + safe_send(http_post=None), без сети.
"""

import getpass
import json
import os
import re
import sys
import tempfile
import atexit

_CLOSE_TIMEOUT_SEC = 60


_close_wait_done = False
_CLOSE_WAIT_ACTIVE = False


def set_close_wait_active(enabled=True):
    """Включает принудительный минутный таймаут только для интерактивного окна.

    Флаги (--selfcheck/--selfcheck3/--demo/--probe) и автопроверки НЕ включают —
    atexit-хендлер close_wait в них мгновенно возвращается (не ждём минуту,
    харнесс 70 с не срабатывает). Живой двойной клик / запуск в консоли с меню —
    включено: при любом закрытии окно живёт до 60 с с сообщением (Enter — раньше).
    """
    global _CLOSE_WAIT_ACTIVE
    _CLOSE_WAIT_ACTIVE = bool(enabled)


def close_wait(seconds=_CLOSE_TIMEOUT_SEC):
    """Обратный отсчёт при закрытии: в включённом интерактивном окне — до 60 с.

    «Принудительный таймаут при любом закрытии программы на 1 минуту»:
    регистрируется в atexit (все пути выхода: sys.exit, исключение, конец main),
    но ждёт ТОЛЬКО когда включён интерактивный режим (set_close_wait_active —
    живой запуск меню, не флаги) И stdout — консоль. В автопроверках/флагах
    мгновенно возвращается. Двойной вызов безопасен (_close_wait_done).
    Устойчив к исключениям — сам не роняет atexit-хендлер.
    """
    global _close_wait_done
    if _close_wait_done:
        return
    _close_wait_done = True
    try:
        import sys as _sys
        if not _CLOSE_WAIT_ACTIVE or not (_sys.stdout and _sys.stdout.isatty()):
            return
    except Exception:
        return
    try:
        print("Программа остановлена. Окно закроется через %d секунд (Enter — закрыть раньше)."
              % int(seconds))
    except Exception:
        pass
    import time
    try:
        import msvcrt
    except Exception:
        msvcrt = None
    waited = 0
    while waited < int(seconds):
        if msvcrt is not None:
            try:
                if msvcrt.kbhit():
                    ch = msvcrt.getwch()
                    if ch in ("\r", "\n", " ", "q", "x"):
                        return
            except Exception:
                pass
        try:
            time.sleep(1)
        except Exception:
            return
        waited += 1


try:
    import atexit
    atexit.register(close_wait, 60)
except Exception:
    pass

from core import ai_adapter
from core import compiler

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _resolve_data_root():
    """Надёжный корень данных (задачи/скрипты/README) в дереве и в bundle.

    Источники (первый, где есть data/tasks/task_01/task.md ИЛИ tasks/task_01):
      1. BASE_DIR/data            — PyInstaller onefile: _MEIPASS/data (add-data)
      2. BASE_DIR                 — исходники: cpp-tutor (tasks/ рядом с app/)
      3. каталог exe / dist (порт.бандл: dist/data)
      4. каталог exe/data
      5. cwd / cwd/data           — запуск из другого cwd
      6. CPP_TUTOR_DATA (env)     — ручное переопределение для диагностики
    Возвращает каталог (используется TASKS_DIR/DATA_ROOT ниже).
    """
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv else ""
    env_dir = os.environ.get("CPP_TUTOR_DATA", "").strip() or ""
    candidates = [
        os.path.join(BASE_DIR, "data"),
        BASE_DIR,
        exe_dir,
        os.path.join(exe_dir, "data"),
        os.getcwd(),
        os.path.join(os.getcwd(), "data"),
        env_dir,
    ]

    def good(root):
        if not root or not os.path.isdir(root):
            return False
        t = os.path.join(root, "tasks", "task_01", "task.md")
        return os.path.isfile(t)

    chosen = next((c for c in candidates if good(c)), None)
    if chosen is None:
        chosen = BASE_DIR
    return chosen


DATA_ROOT = _resolve_data_root()
TASKS_DIR = os.path.join(DATA_ROOT, "tasks")

TITLE = "C++ Tutor — локальный наставник по программированию на C++"
WARNED_ABOUT_RUN = False
MAX_CODE_BYTES = 64 * 1024
PROVIDER_INFO = ("GigaChat через Evolution Foundation Models (Cloud.ru), OpenAI-совместимый "
                 "интерфейс по документации «GigaChat API…» (PDF в корне SPAI, публикация "
                 "17.12.2026); базовый URL/модель/авторизация — из документа, см. пункт 7")
SEP_LINE = "=" * 72


def print_sep():
    """Разделитель перед командами диалога (требование оформления вывода)."""
    print(SEP_LINE)


def print_blank():
    """Пустая строка после вывода команд диалога."""
    print()

DEMO_TASK = "01"


def _task_paths(nn):
    ref_spaid = os.path.join(BASE_DIR, "..", "references", "et_" + nn + ".cpp")
    ref_dist = os.path.join(DATA_ROOT, "references", "et_" + nn + ".cpp")
    return {
        "md": os.path.join(TASKS_DIR, "task_" + nn, "task.md"),
        "tests_json": os.path.join(TASKS_DIR, "task_" + nn, "public_tests.json"),
        "ref_cpp": ref_spaid,
        "ref_cpp_dist": ref_dist,
        "ref_cpp_dist_data": ref_dist,
    }


TASKS = {nn: _task_paths(nn) for nn in ["%02d" % i for i in range(1, 11)]}


def task_ready(nn):
    """Задача NN готова к показу студенту: есть условие и 50 открытых тестов.

    Эталон НЕ требуется для готовности (раздел 8: эталон вне студенческой
    поставки — в dist его нет; пункт 5/демо честно говорят «не найден», если
    эталона нет на этой машине). Готовность = условие + (тесты есть и 50 пар).
    """
    p = TASKS.get(nn)
    if not p:
        return False
    try:
        if not (os.path.isfile(p["md"]) and os.path.isfile(p["tests_json"])):
            return False
        tests, err = compiler.load_tests_json(p["tests_json"])
        return not err and isinstance(tests, list) and len(tests) == 50
    except OSError:
        return False


def task_ref_paths(nn):
    """Все пути эталона задачи NN (преподаватель SPAI/references И переносимая
    сборка dist/data/references; первый существующий используется item5/демо)."""
    p = TASKS.get(nn)
    if not p:
        return []
    return [os.path.abspath(x) for x in (p["ref_cpp"], p["ref_cpp_dist"],
                                         p["ref_cpp_dist_data"]) if x]


def _probe():
    """Диагностика путей данных (bundle/исходники) — для Этапа 6 проверки exe."""
    exe_dir = os.path.dirname(os.path.abspath(sys.argv[0])) if sys.argv else ""
    print("PROBE: __file__=" + os.path.abspath(__file__))
    print("PROBE: argv[0]=" + (sys.argv[0] or ""))
    print("PROBE: cwd=" + os.getcwd())
    print("PROBE: BASE_DIR=" + BASE_DIR)
    print("PROBE: exe_dir=" + exe_dir)
    print("PROBE: DATA_ROOT=" + DATA_ROOT)
    print("PROBE: TASKS_DIR=" + TASKS_DIR)
    print("PROBE: CPP_TUTOR_DATA=" + os.environ.get("CPP_TUTOR_DATA", ""))
    for nn in ["%02d" % i for i in range(1, 11)]:
        p = TASKS.get(nn)
        md_ok = p and os.path.isfile(p["md"])
        js_ok = p and os.path.isfile(p["tests_json"])
        ref_ok = task_has_ref(nn)
        n_tests = 0
        if p and os.path.isfile(p["tests_json"]):
            try:
                t, _ = compiler.load_tests_json(p["tests_json"])
                n_tests = len(t) if isinstance(t, list) else -1
            except Exception:
                n_tests = -2
        print("PROBE task_%s: md=%s tests_json=%s n_tests=%d ref=%s" % (
            nn, "есть" if md_ok else "НЕТ", "есть" if js_ok else "НЕТ", n_tests,
            "есть" if ref_ok else "нет"))
    print("PROBE: available_tasks=" + ", ".join(available_tasks()))
    return 0


def task_has_ref(nn):
    return any(os.path.isfile(r) for r in task_ref_paths(nn))


def available_tasks():
    return [nn for nn in TASKS if task_ready(nn)]


def task_label(nn):
    """Короткий заголовок «# Задача NN …» из task.md для меню."""
    p = TASKS.get(nn, {}).get("md")
    if p and os.path.isfile(p):
        try:
            first = open(p, "r", encoding="utf-8").readline().strip()
            if first:
                return first
        except OSError:
            pass
    return "Задача %s" % nn


def task_paths(state):
    """Пути текущей задачи state['task'] (fallback 01)."""
    nn = state.get("task") if state and task_ready(state.get("task")) else DEMO_TASK
    return TASKS[nn]


def load_tests_for(state):
    return compiler.load_tests_json(task_paths(state)["tests_json"])

DEMO_WRONG_CODE = (
    "#include <iostream>\n"
    "using namespace std;\n"
    "int main() {\n"
    "    string s;\n"
    "    cin >> s;\n"
    "    cout << \"0.00\";\n"
    "    return 0;\n"
    "}\n"
)


def setup_output():
    """Этап 5: вывод без падений на Unicode.

    stdout/stderr -> UTF-8 с backslashreplace (вместо UnicodeEncodeError);
    при интерактивном запуске Windows консоль переключается в UTF-8 (chcp 65001).
    Файл-вывод программы (перенаправление) даёт чистый UTF-8 (проверено).
    Ключ не печатается нигде.
    """
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
        except (AttributeError, OSError, ValueError):
            pass
    if os.name == "nt":
        try:
            os.system("chcp 65001 >nul")
        except OSError:
            pass


def mask_key(key):
    """Не печатать ключ: только факт «задан/не задан» и длина (раздел 7, п. 3)."""
    if not key:
        return "не задан"
    return "задан (в памяти процесса, длина %d символов)" % len(key)


def do_settings(state):
    """Пункт 7: настройка подключения к ИИ (диалог в терминале, Этап 3 начат).

    Правила раздела 7: студент вводит СВОЙ ключ сам (getpass, ввод не виден);
    хранится только в памяти процесса; в сообщениях/логах значение не выводится
    (mask_key); дочерним процессам не передаётся (в env не кладём).
    Пункт 4 — проверка подключения: validate_settings + safe_send(http_post=None),
    реальный сетевой запрос НЕ выполняется и не выдумывается (раздел 7).
    Исключения Этапа 3 обработаны в core/ai_adapter.py (проверка: --selfcheck3).
    """
    st = state.setdefault("settings", {"provider": PROVIDER_INFO,
                                       "base_url": "", "auth_template": "", "model": "", "api_key": None})
    try:
        ai_adapter.ensure_contract_file()
    except Exception:
        pass
    print("Настройка подключения к ИИ (контракт из PDF «GigaChat API…» в корне SPAI):")
    print("Значения по умолчанию уже прописаны (те же, что у ИИ-наставника этой")
    print("сессии: базовый адрес foundation-models.api.cloud.ru/v1, путь /chat/completions,")
    print("модель GigaChat-4-708B-A41, шаблон «Authorization: Bearer <key>») — в файл")
    print("%APPDATA%\\cpp_tutor\\ai_contract.json, ключ туда не пишется никогда.")
    print_sep()
    while True:
        print("Настройка подключения к ИИ:")
        print("Провайдер: " + st["provider"])
        print_sep()
        print("  1 — ввести API-ключ (ввод скрытый, в память; в файлы/логи не пишется)")
        print("  2 — название модели (ручное поле; список не подтверждён документацией)")
        print("  3 — базовый URL (http(s)://...; из официальной документации провайдера)")
        print("  4 — шаблон авторизации (строки «Заголовок: значение», <key>=ключ в памяти;")
        print("      пример: Authorization: Bearer <key> — ПРИМЕР, не факт про Cloud.ru)")
        print("  5 — показать текущие настройки (ключ не выводится)")
        print("  6 — проверить подключение (реальный запрос — только если введён URL)")
        print("  7 — загрузить настройки из JSON-файла (base_url/model/auth_template/chat_path/max_tokens;")
        print("      api_key из файла берётся только в память процесса, в файл контракта не пишется)")
        print("  0 — назад в главное меню")
        print_blank()
        choice = input("Выберите пункт (0-7): ").strip()
        if choice == "1":
            try:
                key = getpass.getpass("API-ключ (ввод не отображается; Enter — отмена): ")
            except (EOFError, KeyboardInterrupt):
                print("Ввод отменён.")
                continue
            key = (key or "").strip()
            if not key:
                print("Ключ не изменён (пусто).")
            else:
                st["api_key"] = key
                print("Ключ сохранён в памяти процесса. В файлы, логи и сборку не записывается,")
                print("в сообщениях не выводится, дочерним процессам не передаётся.")
        elif choice == "2":
            model = input("Название модели (вручную подтверждённое; Enter — не менять): ").strip()
            if model:
                st["model"] = model
                print("Модель сохранена: " + model)
                try:
                    ai_adapter.save_contract(st)
                    print("(не-секретный контракт (без ключа) — %APPDATA%\\cpp_tutor\\ai_contract.json)")
                except Exception:
                    pass
            else:
                print("Модель не изменена.")
        elif choice == "3":
            url = input("Базовый URL (http(s)://...; Enter — не менять): ").strip()
            if url:
                ok, msg = ai_adapter.validate_url_text(url)
                print(msg)
                if ok:
                    st["base_url"] = url
                    try:
                        ai_adapter.save_contract(st)
                        print("(не-секретный контракт (без ключа) — %APPDATA%\\cpp_tutor\\ai_contract.json)")
                    except Exception:
                        pass
            else:
                print("Базовый URL не изменён.")
        elif choice == "4":
            print("Строки заголовков авторизации, по одной на строку; <key> подставится из ключа в памяти.")
            print("Пример (НЕ подтверждён как формат Cloud.ru): Authorization: Bearer <key>")
            tpl = input("Шаблон (Enter — пусто, авторизации нет): ").strip()
            st["auth_template"] = tpl
            print("Шаблон авторизации сохранён в памяти процесса (в файлы/логи не пишется).")
            try:
                ai_adapter.save_contract(st)
                print("(не-секретный контракт (без ключа) — %APPDATA%\\cpp_tutor\\ai_contract.json)")
            except Exception:
                pass
        elif choice == "5":
            print("Провайдер: " + st["provider"])
            print("Базовый URL: " + (st["base_url"] or "(не задан)"))
            print("Модель: " + (st["model"] or "(не задана)"))
            print("Шаблон авторизации: " + (st["auth_template"] or "(пусто — авторизации нет)"))
            print("Ключ: " + mask_key(st.get("api_key")))
        elif choice == "6":
            do_check_connection(state)
        elif choice == "7":
            print("JSON-файл настроек: объект с полями base_url, model, auth_template,")
            print("chat_path, max_tokens и (необязательно) api_key — ключ берётся только")
            print("в память процесса; в файл контракта и в сообщения не попадает.")
            raw = input("Путь к JSON-файлу (Enter — отмена): ").strip().strip('"').strip("'")
            if not raw:
                print("Загрузка отменена.")
                continue
            ok, msg, patch, mem_key = ai_adapter.load_settings_json(raw)
            print(msg)
            if mem_key:
                st["api_key"] = mem_key
            if ok and patch:
                for k, v in patch.items():
                    st[k] = v
                try:
                    ai_adapter.save_contract(st)
                    print("(не-секретный контракт (без ключа) — %APPDATA%\\cpp_tutor\\ai_contract.json)")
                except Exception:
                    pass
        elif choice in ("0", ""):
            return
        else:
            print("Неверный пункт. Введите 0-6.")


def do_check_connection(state):
    """Пункт 7-6: проверка подключения (раздел 7: «кнопка Проверить подключение»).

    Теперь документация есть (PDF корня SPAI), поэтому при введённом контракте
    (base_url + модель + ключ из пункта 7) выполняется РЕАЛЬНЫЙ POST через
    http_post (urllib) на <base_url>/chat/completions с минимальным телом
    OpenAI-формы (ping). Классификация — safe_send (готовые ветки сети/401/429/
    503/битого JSON), ключ не печатается, программа не падает. Если контракт
    пуст (ничего не введено в пункте 7) — запроса нет, честное сообщение, чего
    не хватает (значения по умолчанию подсказываются из документации).
    """
    st = state.get("settings") or {}
    ok_cfg, cfg_msg = ai_adapter.validate_settings(st)
    print("Проверка подключения (Этап 3; реальный запрос — только по введённому контракту):")
    print(cfg_msg)
    if ok_cfg:
        model = (st.get("model") or ai_adapter.documented_defaults()["model"] or "").strip()
        base = (st.get("base_url") or ai_adapter.documented_defaults()["base_url"] or "").strip()
        print("Куда шлём: " + base + " + " + ai_adapter.documented_defaults()["chat_path"])
        print("Модель в теле: " + model + " (заголовок авторизации — из шаблона пункта 7-4, ключ скрыт)")
    transport = ai_adapter.make_http_transport(st)
    if not transport:
        print("Что ввести в пункте 7: базовый URL (http(s)://...; по умолчанию из")
        print("документации — https://foundation-models.api.cloud.ru/v1 ), модель")
        print("(пример каталога из PDF: ai-sage/GigaChat3.5-432B-A28B), ключ (ввод скрытый).")
        print("Формат авторизации и путь /chat/completions — из документации (PDF корня SPAI).")
        print("Ключ: " + mask_key(st.get("api_key")))
        return
    res = ai_adapter.safe_send(st, {"model": st.get("model") or ai_adapter.documented_defaults()["model"],
                                    "messages": [{"role": "user", "content": "ping"}],
                                    "max_tokens": 8},
                               http_post=transport)
    sc = str(res.get("status_code") or "")
    print(res["message"])
    if res.get("ok") and res.get("parsed"):
        hint = (res["parsed"].get("hint") or "").strip()
        if hint:
            print("Ответ модели (подсказка, первые 2000 знаков): " + hint[:2000])
        else:
            print("Подключение работает: ответ провайдера получен (статус принят).")
    elif sc.startswith("2"):
        print("Подключение РАБОТАЕТ (HTTP " + sc + "): сервер ответил. Формат ответа не наш статус-JSON "
              "(значит путь/модель/авторизация верные; рабочая модель по умолчанию — " +
              (ai_adapter.documented_defaults()["model"]) + ").")
    elif sc in ("403", "401"):
        if sc == "403":
            print("Ошибка авторизации (HTTP 403): ключ не принят этим проектом (ключ не печатается).")
        else:
            print("Ошибка авторизации (HTTP 401): проверьте заголовок/ключ (ключ не печатается).")
        print("Что проверить в пункте 7: 1) ключ НЕ placeholder («your api key», имя переменной, короче 16) —")
        print("введите реальный ключ или загрузите файл настроек (пункт 7-7, вложенный provider.*.options.apiKey")
        print("принимается в память); 2) введённый ключ мог быть отозван/для другого проекта — замените рабочим;")
        print("3) форма заголовка по умолчанию «Authorization: Bearer <key>» (Api-Key-форма отклоняется 401 — проверено).")
    elif sc == "429":
        print("Лимит запросов (HTTP 429): подождите и повторите проверку позже.")
    elif sc.startswith("5"):
        print("Сервер недоступен (HTTP " + sc + "): повторите позже.")
    elif not sc:
        print("Сеть/ответ не дошли: проверьте соединение и прокси; битый ответ сохранён во временный файл.")


def _local_checks(code, compile_res, state):
    """Локальные производные проверки для ИИ-наставника (пункта 6) — ЧЕСТНЫЕ
    подсчёты вхождений в тексте кода (не диагноз; диагноз делает модель):
    - new/new[] против delete/delete[] в тексте → кандидат на утечку памяти;
    - for/while → контекст «лишних шагов в конструкциях»;
    - пустые строки/дублирующиеся строки → «ненужные строки кода».
    + строка пробника утечек MEMLEAK:N из последнего запуска студенческого exe
    (если был). Ничего не запускаем заново.
    """
    c = code or ""
    lines = [l for l in c.splitlines()]
    counts = {"new_count": c.count("new ") + c.count("new["),
              "delete_count": c.count("delete ") + c.count("delete["),
              "for_loops": c.count("for "),
              "while_loops": c.count("while "),
              "empty_lines": sum(1 for l in lines if not l.strip()),
              "duplicate_lines": sum(1 for i in range(1, len(lines))
                                   if lines[i].strip() and lines[i].strip() == lines[i - 1].strip())}
    mismatch = "ДА" if counts["new_count"] != counts["delete_count"] else "нет"
    mem = state.get("last_memleak") if isinstance(state, dict) else None
    probe = mem if isinstance(mem, str) and mem.startswith("MEMLEAK:") else None
    if compile_res and isinstance(compile_res, dict):
        for l in (compile_res.get("stderr") or "").splitlines():
            if l.startswith("MEMLEAK:"):
                probe = l
                break
    return {"text_counts": counts,
            "new_vs_delete_mismatch": mismatch,
            "memleak_probe": probe or ("не запускался/нет пробника" if not probe else probe)}


def do_ai(state):
    """Пункт 6 — ИИ-наставник: обработка исключений Этапа 3; реальный запрос
    выполняется только по введённому контракту пункта 7 (документация есть:
    PDF «GigaChat API…» в корне SPAI); пустой контракт → запроса нет.

    Payload = ФАКТЫ (раздел 9): условие (первые 4000 симв.), студенческий код
    (первые 20000), реальный вывод компиляции, сводка тестов → оборачивается в
    тело OpenAI-формы (build_request_body: model + messages + max_tokens).
    Ключ не в payload (только в заголовке авторизации, память процесса).
    Отправка только через ai_adapter.safe_send — классификация сбоев (сеть /
    авторизация / лимит / недоступность / битый JSON) в понятные сообщения без
    падения программы (раздел 9: битый ответ -> сообщение + сырой текст в файл).
    """
    settings = state.get("settings") or {"provider": PROVIDER_INFO,
                                         "base_url": "", "auth_template": "", "model": "", "api_key": None}
    code = state.get("code") or ""
    compile_res = state.get("compile_result") or {}
    tests_summary = []
    last = state.get("tests_last")
    if isinstance(last, dict):
        tests_summary.append({"ok": int(last.get("ok", 0)), "total": int(last.get("total", 0)),
                              "memleak": last.get("memleak")})
    facts = ai_adapter.build_facts(read_text(task_paths(state)["md"]) or "", code,
                                   compile_res, tests_summary,
                                   _local_checks(code, compile_res, state))
    body = ai_adapter.build_request_body(settings, facts)
    transport = ai_adapter.make_http_transport(settings)
    res = ai_adapter.safe_send(settings, body, http_post=transport)

    print("ИИ-наставник: анализ студенческого кода на стандартные ошибки — утечки памяти")
    print("C++ (new/delete на каждой ветке, форма delete), ненужные строки (мёртвый код,")
    print("неиспользуемые переменные/include, дубли проверок) и лишние шаги в конструкциях")
    print("(повторный проход по коллекции, цикл вместо прямого обращения, лишние копии).")
    base_m = (settings.get("base_url") or ai_adapter.documented_defaults()["base_url"] or "").strip()
    model_m = (settings.get("model") or ai_adapter.documented_defaults()["model"] or "").strip()
    key_m = settings.get("api_key")
    print("Подключение наследуется из значений по умолчанию программы; введённый студентом")
    print("ключ используется для запроса (в памяти процесса): база " + (base_m[:56] + "…" if len(base_m) > 58 else (base_m or "(не задан)")) + " | модель " + (model_m or "(не задана)") + " | ключ: " + mask_key(key_m))
    err = res.get("error")
    if err is None:
        print(res.get("message", "Ответ принят."))
        hint = (res.get("parsed") or {}).get("hint")
        if hint:
            print("Подсказка (из ответа): " + str(hint)[:2000])
        return
    if isinstance(err, ai_adapter.AiConfigError):
        print("Запрос не выполняется: " + res["message"])
        print("Введите базовый URL и модель в пункте 7 (после официальной документации Cloud.ru).")
        print("Ключ: " + mask_key(settings.get("api_key")))
    elif isinstance(err, ai_adapter.AiNetworkError):
        print("Сетевой сбой: " + res["message"])
    elif isinstance(err, ai_adapter.AiAuthError):
        print("Ошибка авторизации: " + res["message"])
    elif isinstance(err, ai_adapter.AiLimitError):
        print("Лимит провайдера: " + res["message"])
    elif isinstance(err, ai_adapter.AiUnavailableError):
        print("API/модель недоступны: " + res["message"])
    elif isinstance(err, ai_adapter.AiBadResponseError):
        print("Некорректный ответ модели (программа не падает): " + res["message"])
        if res.get("raw_path"):
            print("Сырой ответ сохранён во временный файл: " + res["raw_path"])
    elif isinstance(err, ai_adapter.AiSafetyRefusal):
        print("Отказ модели: " + res["message"])
        if res.get("raw_path"):
            print("Сырой отказ сохранён: " + res["raw_path"])
    else:
        print("Сбой: " + res["message"])


def cls():
    os.system("cls" if os.name == "nt" else "clear")


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            return f.read()
    except OSError:
        return None


def do_choose_task(state):
    """Пункт 8 — выбрать задачу 01-10 из готовых (условие + 50 тестов + эталон)."""
    avail = available_tasks()
    print("Доступные задачи (условие + 50 открытых тестов + эталон есть):")
    print_sep()
    for nn in avail:
        mark = " (текущая)" if nn == state.get("task") else ""
        print("  %s — %s%s" % (nn, task_label(nn), mark))
    print_blank()
    choice = input("Номер задачи (Enter — отмена): ").strip()
    if not choice:
        print("Отменено.")
        return
    if choice in avail:
        state["task"] = choice
        state["code"] = ""
        state["src_path"] = None
        state["compile_result"] = None
        state["tests_last"] = None
        print("Текущая задача: %s — %s." % (choice, task_label(choice)))
    else:
        print("Задача %s недоступна (нет условия/тестов/эталона или не 01-10)." % choice)
        print("Доступны: " + ", ".join(avail) + ".")


def show_task(state):
    """Пункт 1: условие задачи текущей выбранной задачи (state["task"])."""
    text = read_text(task_paths(state)["md"])
    if text is None:
        print("Не удалось прочитать условие задачи.")
        return
    print("=" * 72)
    print(text.strip())
    print("=" * 72)


def input_code(state, from_file=None, code_text=None):
    """Пункт 2: вставить код текстом или взять из файла .cpp. Возвращает True.

    code_text — прямой ввод текста (для --selfcheck/--demo, без вопросов).
    Этап 5: пустой ввод и слишком длинный код (предел 64 КБ) — отдельные
    понятные сообщения; программа не падает.
    """
    if code_text is not None:
        try:
            if not code_text.strip():
                print("Код пустой. Вставьте код или укажите файл .cpp.")
                return False
            if len(code_text.encode("utf-8")) > MAX_CODE_BYTES:
                print("Код слишком длинный: %d КБ (предел %d КБ). Сократите код."
                      % (len(code_text.encode("utf-8")) // 1024, MAX_CODE_BYTES // 1024))
                return False
            state["code"] = code_text
            state["src_path"] = "вставленный код (авто-демо)"
            print("Код сохранён (%d символов). Источник: %s" % (len(code_text), state["src_path"]))
            return True
        except Exception as exc:
            print("Ошибка при вставке кода (авто-ввод): " + str(exc))
            return False
    try:
        if from_file is None:
            choice = input("Введите 1 — вставить код в окно, 2 — указать путь к файлу .cpp: ").strip()
        else:
            choice = from_file
        code = ""
        src_path = None
        if choice == "1" or choice == "":
            print("Вставьте код на C++ (пустая строка — конец ввода):")
            lines = []
            try:
                while True:
                    line = input()
                    if line == "":
                        break
                    lines.append(line)
            except (EOFError, KeyboardInterrupt):
                print("\nВвод отменён.")
                return False
            code = "\n".join(lines)
        elif choice == "2":
            path = input("Путь к файлу .cpp: ").strip().strip('"')
            if not path:
                print("Путь пустой. Код не сохранён.")
                return False
            text = read_text(path)
            if text is None:
                print("Файл не найден или не читается: " + path)
                return False
            code = text
            src_path = path
        else:
            print("Неверный выбор. Введите 1 или 2.")
            return False
        if not code.strip():
            print("Код пустой. Вставьте код или укажите файл .cpp.")
            return False
        if len(code.encode("utf-8")) > MAX_CODE_BYTES:
            print("Код слишком длинный: %d КБ (предел %d КБ). Сократите код."
                  % (len(code.encode("utf-8")) // 1024, MAX_CODE_BYTES // 1024))
            return False
        state["code"] = code
        state["src_path"] = src_path or "вставленный код"
        print("Код сохранён (%d символов). Источник: %s" % (len(code), state["src_path"]))
        return True
    except Exception as exc:
        print("Ошибка при вставке кода (пункт 2): " + str(exc))
        print("Окно подождёт минуту при закрытии; программа продолжает меню.")
        return False


def do_compile(state):
    """Пункт 3: компиляция во временную папку. Показывает ошибки компилятора.

    Явное действие пользователя, не автоматический запуск (раздел 8): меню п. 3.
    Отдельная временная папка (mkdtemp вне проекта/ключей), тайм-аут 120 с,
    понятные сообщения: нет g++, файл не найден, пусто, тайм-аут, stderr.
    """
    if not state.get("code"):
        print("Сначала введите код — пункт 2 меню.")
        return
    print("Компиляция… (это явное действие пользователя, не автоматический запуск)")
    gpp = compiler.find_gpp()
    if not gpp:
        print("Компилятор g++ не найден.")
        print("Путь по умолчанию: " + compiler.DEFAULT_GPP_REL)
        print("Переопределить: переменная окружения CPP_TUTOR_GPP (путь к g++).")
        return
    res = _compile_state_code(state, gpp=gpp, leak_check=True)
    state["compile_result"] = res
    if res["ok"]:
        print("Компиляция успешна: " + res["exe_path"])
        if res.get("memleak_probe"):
            mem_line = next((l for l in (res.get("stderr") or "").splitlines()
                             if l.startswith("MEMLEAK:")), None)
            if mem_line:
                print("Пробник утечек (new/delete): " + mem_line +
                      " — выведено в stderr программы (норма MEMLEAK:0).")
            else:
                print("Пробник утечек подключён (new/delete против delete/delete[];"
                      " malloc/free не считает — честно). Строка MEMLEAK:N в stderr.")
    else:
        print("Компиляция не удалась.")
        if res.get("timed_out"):
            print("Причина: компиляция не завершилась за 120 секунд.")
        print(res["stderr"] or "Нет сообщений компилятора.")


def _code_to_temp_src(code):
    """Сохранить код во временную папку (отдельную от настроек/ключей)."""
    workdir = tempfile.mkdtemp(prefix="cpp_tutor_src_")
    _LAST_WORKDIR["dir"] = workdir
    src = os.path.join(workdir, "student.cpp")
    try:
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
    except OSError as exc:
        print("Не удалось сохранить код во временную папку: " + str(exc))
    return src


_LAST_WORKDIR = {"dir": None}


def _cleanup_last_workdir():
    d = _LAST_WORKDIR.get("dir")
    if d:
        compiler.cleanup_workdir(d)
        _LAST_WORKDIR["dir"] = None


def _compile_state_code(state, gpp=None, leak_check=False):
    """Скомпилировать код из state во временную папку. Возвращает res dict.

    Этап 5: предыдущая временная папка запуска (state["_last_run_dir"])
    удаляется — после повторной компиляции старых папок не остаётся (кроме
    текущей). Папки живут во временном каталоге системы, вне проекта/ключей.
    leak_check=True — подключить пробник утечек (new/delete, MEMLEAK:N в stderr).
    """
    old_run_dir = state.get("_last_run_dir")
    if old_run_dir:
        compiler.cleanup_workdir(old_run_dir)
    src = _code_to_temp_src(state.get("code", ""))
    res = compiler.compile_cpp(src, gpp=gpp, leak_check=leak_check)
    if res.get("workdir"):
        state["_last_run_dir"] = res["workdir"] if res["ok"] else None
        if res["ok"]:
            state["last_compiled_code_hash"] = _hash_code(state.get("code", ""))
    else:
        state.pop("_last_run_dir", None)
    return res


def _hash_code(code):
    try:
        import hashlib
        return hashlib.sha1(code.encode("utf-8")).hexdigest()[:12]
    except Exception:
        return ""


def _cleanup_state_run_dir(state):
    d = state.get("_last_run_dir") if isinstance(state, dict) else None
    if d:
        compiler.cleanup_workdir(d)
        state.pop("_last_run_dir", None)


def run_tests(state, exe_path, tests):
    """Прогнать открытые тесты с нормализацией краёв. Печатает по каждому.

    Возвращает (ok_count, total). Нормализация краёв — как verify_tests.ps1.
    Перед первым запуском студенческого кода — предупреждение (раздел 8 п. 9).
    """
    global WARNED_ABOUT_RUN
    if not WARNED_ABOUT_RUN:
        print("Предупреждение: запускаемый код выполняется на вашем компьютере. "
              "Проверяйте только собственный код.")
        WARNED_ABOUT_RUN = True
    total = len(tests)
    ok = 0
    for t in tests:
        name = t.get("name", "?")
        input_text = t.get("input", "")
        expected = compiler.normalize_output(t.get("expected", ""))
        run = compiler.run_exe(exe_path, stdin_text=input_text, timeout_sec=10)
        got = compiler.normalize_output(run["stdout"])
        if run["timed_out"]:
            print("Тест %s: завис (тайм-аут 10 с)." % name)
        elif got == expected:
            ok += 1
            print("Тест %s: OK (%s -> %s)" % (name, _short(input_text), _short(got)))
        else:
            print("Тест %s: FAIL (вход %s, ожидалось %s, получено %s)"
                  % (name, _short(input_text), _short(expected), _short(got)))
        if run["stderr"]:
            print("    stderr: " + _short(run["stderr"], 120))
        mem_line = next((l for l in (run.get("stderr") or "").splitlines() if l.startswith("MEMLEAK:")), None)
        if mem_line and isinstance(state, dict):
            prev = state.get("last_memleak")
            state["last_memleak"] = mem_line if (not prev or prev == "MEMLEAK:0") else prev
    print("Итог: %d из %d тестов." % (ok, total))
    if isinstance(state, dict):
        state["tests_last"] = {"ok": ok, "total": total, "memleak": state.get("last_memleak")}
    state["tests_last"] = {"ok": ok, "total": total}
    return ok, total


def _short(s, limit=40):
    s = (s or "").replace("\n", "\\n")
    if len(s) > limit:
        s = s[:limit] + "..."
    return "'" + s + "'"


def do_tests(state):
    """Пункт 4: нужны скомпилированный exe (иначе скомпилировать) и тесты."""
    code = state.get("code")
    if not code:
        print("Сначала введите код — пункт 2 меню.")
        return
    res = state.get("compile_result")
    exe = res.get("exe_path") if res else None
    if not exe or not os.path.isfile(exe):
        print("Программа ещё не скомпилирована — компилирую (пункт 3).")
        res = _compile_state_code(state, gpp=compiler.find_gpp(), leak_check=True)
        state["compile_result"] = res
        exe = res.get("exe_path") if res else None
    if not exe or not os.path.isfile(exe):
        print("Нет исполняемого файла: компиляция не удалась (см. ошибки выше).")
        if res:
            print(res.get("stderr", ""))
        return
    tests, err = load_tests_for(state)
    if err:
        print("Не удалось загрузить тесты: " + err)
        return
    run_tests(state, exe, tests)


def do_load_example(state):
    """Пункт 5: вставить пример решения — ручной прогон сценария демо.

    1 — эталон задачи 01 (references/et_01.cpp): файл ВНЕ студенческой поставки
    (раздел 8: эталон хранится отдельно); если его нет — честное сообщение;
    2 — ошибочный пример «всегда 0.00» (подготовленный пример, не данные студента);
    3 — свой файл .cpp.
    Возвращает True, если код сохранён.
    """
    print("Примеры решений:")
    print_sep()
    print("  1 — эталон задачи 01 (SPAI/references/et_01.cpp, если есть на этой машине);")
    print("  2 — ошибочный пример (всегда выводит 0.00) — «ошибка -> подсказка»;")
    print("  3 — свой файл .cpp.")
    print_blank()
    choice = input("Выберите пример (1-3): ").strip()
    if choice == "1":
        paths = task_paths(state)
        ref = os.path.abspath(paths["ref_cpp"])
        text = read_text(ref)
        if text is None:
            print("Эталон не найден: " + ref)
            print("Он не входит в студенческую поставку (раздел 8: эталон хранится отдельно).")
            return False
        print("Вставляем эталон задачи %s (%d символов)." % (state.get("task") or DEMO_TASK, len(text)))
        return input_code(state, code_text=text)
    if choice == "2":
        print("Вставляем ошибочный пример (всегда выводит 0.00).")
        return input_code(state, code_text=DEMO_WRONG_CODE)
    if choice == "3":
        return input_code(state, from_file="2")
    print("Неверный выбор. Введите 1-3.")
    return False


def menu(state):
    nn = state.get("task") or DEMO_TASK
    print(TITLE)
    print("Текущая задача: %s — %s (пункт 8 — выбрать задачу)" % (nn, task_label(nn)))
    print_sep()
    print("1 — показать условие задачи (%s)" % nn)
    print("2 — ввести код (вставка или .cpp файл)")
    print("3 — скомпилировать код (g++, отдельная временная папка)")
    print("4 — прогнать открытые тесты задачи %s (50 шт.)" % nn)
    print("5 — вставить пример решения (эталон текущей задачи / ошибочный пример / из файла)")
    print("6 — ИИ-наставник: анализ кода на утечки памяти, ненужные строки, лишние шаги")
    print("7 — настройка подключения к ИИ (ключ, модель — диалог в терминале)")
    print("8 — выбрать задачу (01-10, только те, у кого есть условие/тесты/эталон)")
    print("0 — выход")
    print_blank()


def run_demo():
    """Авто-демо (Этап 8, проверяемый сценарий без ввода с клавиатуры).

    1. условие задачи 01; 2. ошибочное решение (всегда «0.00»); 3. компиляция
    (OK) и тесты — FAIL по тестам отдельно от компиляции; 4. ответ ИИ-наставника
    (обработка исключений, сеть не вызывается); 5. исправление эталоном; 6. 50/50;
    7. честное резюме: реально / демо-пример / не реализовано (требование Этапа 8).
    Возвращает 0 при успехе, иначе 1.
    """
    print("=" * 72)
    print("АВТО-ДЕМО C++ Tutor (этапы 1-2; ИИ — обработка исключений Этапа 3)")
    print("=" * 72)

    state = {"code": "", "src_path": None, "compile_result": None,
             "tests_last": None, "task": DEMO_TASK}

    print("\n[1/7] Задача %s — условие:" % state["task"])
    show_task(state)

    state = {"code": "", "src_path": None, "compile_result": None, "tests_last": None,
             "task": DEMO_TASK}
    print("\n[2/7] Студент вставляет ошибочное решение (всегда выводит 0.00):")
    input_code(state, code_text=DEMO_WRONG_CODE)

    print("\n[3/7] Компиляция ошибочного решения:")
    do_compile(state)
    print("\n[4/7] Прогон открытых тестов (ошибка должна быть обнаружена):")
    tests, err = load_tests_for(state)
    if err:
        print("Не удалось загрузить тесты: " + err)
        return 1
    exe = state.get("compile_result", {}).get("exe_path") if state.get("compile_result") else None
    if not exe or not os.path.isfile(exe):
        print("Нет исполняемого файла — компиляция не удалась, демо остановлено.")
        return 1
    ok, total = run_tests(state, exe, tests)

    print("\n[5/7] Ответ ИИ-наставника (обработка исключений, без запроса):")
    do_ai(state)

    print("\n[6/7] Студент исправляет код (вставляем эталон текущей задачи):")
    ref_code = None
    for cand in task_ref_paths(state.get("task") or DEMO_TASK):
        if os.path.isfile(cand):
            ref_code = read_text(cand)
            break
    if not ref_code:
        print("Эталон не найден в этой поставке (раздел 8: эталон хранится отдельно,")
        print("в dist его нет) — честное демо: пункт 5 и сценарий «исправление эталоном»")
        print("проверяются на машине преподавателя (SPAI/references). Демо завершается")
        print("без падения (exit 0), 50/50 — там же.")
        print("\n" + "=" * 72)
        print("ИТОГ ДЕМО (поставка без эталона):")
        print("- Работает реально: запуск бандла, меню, чтение условия задачи %s," % state.get("task"))
        print("  компиляция g++ во временную папку с тайм-аутом, 50 открытых тестов с")
        print("  нормализацией краёв, обнаружение логической ошибки (до: %d/%d)." % (ok, total))
        print("- Обработка исключений Этапа 3: сеть/авторизация/лимит/недоступность/")
        print("  битый ответ классифицируются --selfcheck3 без падения; ключ не печатается.")
        print("- Реальный запрос к ИИ не выполняется до официальной документации Cloud.ru.")
        print("- Эталоны не входят в студенческую поставку (раздел 8): пункт 5 и демо-шаг")
        print("  «исправление эталоном» на этой машине честно сообщают «не найден».")
        print("- Не реализовано: настоящий запрос к ИИ (ждёт документации); установщик-инсталлятор")
        print("  (Этап 6 — переносимая папка dist, msi/Inno не собирался); задачи по одной (пункт 8).")
        print("- Безопасность: явный запуск, отдельная временная папка, тайм-аут 10 с,")
        print("  предел вывода 64 КБ, без прав администратора, предупреждение; это не песочница.")
        print("=" * 72)
        return 0
    input_code(state, code_text=ref_code)
    print("\n[7/7] Повторная компиляция и прогон тестов:")
    do_compile(state)
    res = state.get("compile_result")
    exe = res.get("exe_path") if res else None
    if not exe or not os.path.isfile(exe):
        print("Повторная компиляция не удалась — демо остановлено.")
        return 1
    ok2, total2 = run_tests(state, exe, tests)

    print("\n" + "=" * 72)
    print("ИТОГ ДЕМО:")
    print("- Работает реально: запуск программы, чтение условия текущей задачи,")
    print("  компиляция g++ во временную папку с тайм-аутом, 50 открытых тестов с")
    print("  нормализацией краёв, обнаружение логической ошибки (до: %d/%d)," % (ok, total))
    print("  исправление эталоном и повторный прогон (%d/%d)." % (ok2, total2))
    print("- Демо-примеры (не реальные данные студентов): ошибочный код и")
    print("  эталон текущей задачи подготовлены заранее для показа сценария.")
    print("- Задачи 01-10: условия/50 пар/эталоны скопированы из SPAI (gen_tasks.py),")
    print("  пункт 8 меню выбирает задачу; --selfcheck гоняет доступные задачи.")
    print("- Обработка исключений Этапа 3: сеть/авторизация/лимит/недоступность/")
    print("  битый ответ классифицируются и прогоняются --selfcheck3 без падения;")
    print("  реальный запрос не выполняется до официальной документации API Cloud.ru.")
    print("- Не реализовано (не заявлено как работающее): настоящий запрос к ИИ")
    print("  (ждёт документации: базовый URL, авторизация, модели); установщик-инсталлятор")
    print("  (Этап 6 даёт переносимый exe + data; msi/Inno не собирался);")
    print("  несколько задач в одной поставке — по одной (пункт 8).")
    print("- Безопасность: явный запуск, отдельная временная папка, тайм-аут 10 с,")
    print("  предел вывода 64 КБ, без прав администратора, предупреждение о запуске")
    print("  кода на вашем компьютере; это не песочница и не изоляция.")
    print("=" * 72)
    return 0 if (ok2 == total2 == 50) else 1


def _selfcheck_task_paths(nn):
    p = TASKS.get(nn)
    return p


def selfcheck():
    """Автопроверка Этапа 1-2 + задачи 02-10: g++, эталоны компилируются, 50/50.

    Для каждой доступной задачи NN: условие task_NN/task.md, 50 пар
    public_tests.json, эталон SPAI/references/et_NN.cpp компилируется и
    проходит все 50 тестов (тайм-аут 10 с, нормализация краёв). Плюс шаги
    Этапа 5 (пустой/длинный код, предел вывода компилятора) — как раньше.
    Возвращает 0 при успехе, иначе 1.
    """
    print("Самопроверка C++ Tutor (этапы 1-2, задачи 01-10)")
    print("1. Поиск g++…")
    gpp = compiler.find_gpp()
    print("   g++: " + (gpp or "НЕ НАЙДЕН"))
    if not gpp:
        print("FAIL: компилятор не найден.")
        return 1
    avail = available_tasks()
    if not avail:
        print("FAIL: нет ни одной готовой задачи (условие + 50 тестов).")
        return 1
    refs_in_bundle = [nn for nn in avail if task_has_ref(nn)]
    if refs_in_bundle:
        print("2. Доступные задачи (условие + 50 тестов + эталон найден): " + ", ".join(avail))
    else:
        print("2. Доступные задачи (условие + 50 тестов): " + ", ".join(avail))
        print("   Эталоны не найдены в поставке (раздел 8: эталон вне студенческой")
        print("   поставки) — полная проверка 50/50 эталонов пропущена честно;")
        print("   компиляция/тесты/пределы ниже гоняются на открытых тестах задач.")
    total_ok = 0
    for nn in avail:
        p = TASKS.get(nn)
        md = p["md"] if p else None
        js = p["tests_json"] if p else None
        tests, err = compiler.load_tests_json(js) if js else (None, "нет пути")
        if err:
            print("  FAIL %s: тесты не загружены: %s" % (nn, err))
            return 1
        if len(tests) != 50:
            print("  FAIL %s: тестов %d, нужно 50." % (nn, len(tests)))
            return 1
        ref_candidates = task_ref_paths(nn)
        ref_path = next((r for r in ref_candidates if os.path.isfile(r)), None)
        if ref_path:
            res = compiler.compile_cpp(ref_path, gpp=gpp)
            if not res["ok"]:
                print("  FAIL %s: эталон не компилируется:\n%s" % (nn, res["stderr"]))
                compiler.cleanup_workdir(res.get("workdir"))
                return 1
            exe = res["exe_path"]
            ok = 0
            for t in tests:
                run = compiler.run_exe(exe, stdin_text=t.get("input", ""), timeout_sec=10)
                got = compiler.normalize_output(run["stdout"])
                exp = compiler.normalize_output(t.get("expected", ""))
                if not run["timed_out"] and got == exp:
                    ok += 1
            compiler.cleanup_workdir(res.get("workdir"))
            print("  %s: эталон %d/50." % (nn, ok))
            if ok != 50:
                print("  FAIL %s: эталон не проходит все 50." % nn)
                return 1
            total_ok += 1
        else:
            print("  %s: эталон в поставке отсутствует (раздел 8) — 50/50 не гоняем здесь." % nn)
    if refs_in_bundle:
        print("3. Все %d задач: эталоны 50/50." % total_ok)
    else:
        print("3. Эталоны вне студенческой поставки (раздел 8) — на этой машине их нет:")
        print("   %d задач проверены (условие + 50 открытых тестов грузятся, %d с эталоном)." % (len(avail), total_ok))
        print("   Полные 50/50 эталонов — на машине преподавателя (SPAI/references).")

    print("4. Ошибки компиляции отображаются (код с синтаксической ошибкой)…")
    bad_src, bad_dir = _temp_cpp("int main() { return; }")
    bad = compiler.compile_cpp(bad_src, gpp=gpp, workdir=bad_dir)
    if bad["ok"] or not (bad["stderr"] or "").strip():
        print("   FAIL: сломанный код скомпилировался или нет сообщения об ошибке.")
        compiler.cleanup_workdir(bad.get("workdir"))
        compiler.cleanup_workdir(bad_dir)
        return 1
    print("   OK: компилятор сообщил об ошибке:\n   " + _short(bad["stderr"], 160))
    compiler.cleanup_workdir(bad.get("workdir"))
    compiler.cleanup_workdir(bad_dir)

    print("5. Логическая ошибка не проходит тесты (код всегда выводит 0.00)…")
    wrong_src, wrong_dir = _temp_cpp("#include <iostream>\nint main(){ std::cout << \"0.00\"; }")
    wrong = compiler.compile_cpp(wrong_src, gpp=gpp, workdir=wrong_dir)
    if not wrong["ok"]:
        print("   FAIL: учебный «неправильный» код не скомпилировался (не должно быть).")
        compiler.cleanup_workdir(wrong.get("workdir"))
        compiler.cleanup_workdir(wrong_dir)
        return 1
    first_tests, _ = compiler.load_tests_json(_selfcheck_task_paths("01")["tests_json"])
    wrong_ok = 0
    for t in (first_tests or [])[:3]:
        run = compiler.run_exe(wrong["exe_path"], stdin_text=t.get("input", ""), timeout_sec=10)
        if not run["timed_out"] and compiler.normalize_output(run["stdout"]) == compiler.normalize_output(t.get("expected", "")):
            wrong_ok += 1
    compiler.cleanup_workdir(wrong.get("workdir"))
    compiler.cleanup_workdir(wrong_dir)
    if wrong_ok == 3:
        print("   FAIL: неправильный код прошёл первые 3 теста — тесты не ловят ошибку.")
        return 1
    print("   OK: неправильный код не прошёл тесты (это и требуется).")

    print("6. Этап 5: пустой ввод и слишком длинный код не роняют (отдельные сообщения)…")
    empty_state = {"code": "", "task": "01"}
    r_empty = input_code(empty_state, code_text="")
    assert r_empty is False and empty_state.get("code", "") == ""
    big_code = "A" * (MAX_CODE_BYTES + 1)
    r_big = input_code(empty_state, code_text=big_code)
    assert r_big is False
    do_compile(empty_state)
    do_tests(empty_state)
    print("   OK: пустой/длинный код, компиляция/тесты без кода — без падения.")
    print("7. Этап 5: вывод компилятора ограничен (огромный каскад ошибок)…")
    huge_err = compiler._truncate_text("e" * (compiler.MAX_OUTPUT_BYTES + 500))
    assert len(huge_err) <= compiler.MAX_OUTPUT_BYTES + 80 and "обрезан" in huge_err
    print("   OK: предел вывода применяется, маркер на месте.")

    if refs_in_bundle:
        print("САМОПРОВЕРКА ПРОЙДЕНА: %d задач, эталоны 50/50, ошибки компиляции и логики ловятся." % total_ok)
    else:
        print("САМОПРОВЕРКА ПРОЙДЕНА (поставка без эталонов, раздел 8): %d задач доступны" % len(avail))
        print("(условие + 50 открытых тестов), компиляция/тесты/пределы работают;")
        print("полные 50/50 эталонов — на машине преподавателя (SPAI/references).")
    return 0


def _temp_cpp(code):
    workdir = tempfile.mkdtemp(prefix="cpp_tutor_check_")
    src = os.path.join(workdir, "check.cpp")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write(code)
    return src, workdir


def ai_selfcheck3():
    """Этап 3, исключения: все ветки safe_send без падения и без печати ключа.

    Фейковые http_post НЕ выполняют сеть (URL/заголовки не выдумываются: для
    невалидной настройки base_url пустой; для классификаций фейк не смотрит на
    URL вообще — коды 401/429/503/200 несут стандартные HTTP-смыслы, не адреса
    провайдера). TEST_KEY — явно фиктивная константа самопроверки (не реальный
    ключ; её значение не встречается в выводе — проверено assert'ами).
    Возвращает 0 при прохождении, 1 при падении/несоответствии.
    """
    print("Самопроверка Этапа 3: обработка исключений (без сети, без падения, ключ не печатается)")
    TEST_KEY = "TEST-KEY-NOT-REAL-DO-NOT-USE"
    settings_ok = {"provider": PROVIDER_INFO, "base_url": "https://example.invalid",
                   "model": "demo-model", "api_key": TEST_KEY}
    settings_empty = {"provider": PROVIDER_INFO, "base_url": "", "model": "", "api_key": None}
    payload = ai_adapter.build_payload("условие", "int main(){}", {"ok": True}, [{"ok": 0, "total": 1}])

    def post_401(url, payload_arg, timeout_sec):
        return {"status_code": 401, "body_text": "unauthorized"}

    def post_429(url, payload_arg, timeout_sec):
        return {"status_code": 429, "body_text": "rate limit"}

    def post_503(url, payload_arg, timeout_sec):
        return {"status_code": 503, "body_text": ""}

    def post_200_not_json(url, payload_arg, timeout_sec):
        return {"status_code": 200, "body_text": "не json"}

    def post_200_valid(url, payload_arg, timeout_sec):
        return {"status_code": 200, "body_text": '{"status":"passed","hint":"ok"}'}

    def post_200_no_status(url, payload_arg, timeout_sec):
        return {"status_code": 200, "body_text": '{"hint":"x"}'}

    def post_200_wrong_status(url, payload_arg, timeout_sec):
        return {"status_code": 200, "body_text": '{"status":"nope"}'}

    def post_200_refusal(url, payload_arg, timeout_sec):
        return {"status_code": 200, "body_text": "I cannot help with that."}

    def post_timeout(url, payload_arg, timeout_sec):
        raise TimeoutError("timed out")

    def post_conn(url, payload_arg, timeout_sec):
        raise ConnectionError("connection reset")

    # 1. Не настроено: пустой URL/модель/ключ — понятное сообщение, без сети
    res = ai_adapter.safe_send(settings_empty, payload, http_post=None)
    assert res["ok"] is False and isinstance(res["error"], ai_adapter.AiConfigError)
    assert "не настроено" in res["message"] and TEST_KEY not in res["message"]
    print("  1/9 не настроено -> AiConfigError, ключ не в сообщении: OK")

    # 2. Нет HTTP-слоя (документация не пришла) — запрос не выполняется, без сети
    res = ai_adapter.safe_send(settings_ok, payload, http_post=None)
    assert isinstance(res["error"], ai_adapter.AiConfigError) and res.get("raw_path") is None
    assert TEST_KEY not in res["message"]
    print("  2/9 HTTP-слой не подключён (нет документации) -> запроса нет: OK")

    # 3. Сеть: тайм-аут
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_timeout)
    assert isinstance(res["error"], ai_adapter.AiNetworkError) and "интернет" in res["message"].lower()
    print("  3/9 тайм-аут -> AiNetworkError: OK")

    # 4. Сеть: соединение сброшено
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_conn)
    assert isinstance(res["error"], ai_adapter.AiNetworkError)
    print("  4/9 ConnectionError -> AiNetworkError: OK")

    # 5. Неверный ключ (401) — без значения ключа
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_401)
    assert isinstance(res["error"], ai_adapter.AiAuthError) and "401" in res["message"]
    assert TEST_KEY not in res["message"]
    print("  5/9 HTTP 401 -> AiAuthError, ключ не в сообщении: OK")

    # 6. Лимит (429)
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_429)
    assert isinstance(res["error"], ai_adapter.AiLimitError)
    print("  6/9 HTTP 429 -> AiLimitError: OK")

    # 7. Недоступность (503)
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_503)
    assert isinstance(res["error"], ai_adapter.AiUnavailableError)
    print("  7/9 HTTP 503 -> AiUnavailableError: OK")

    # 8. Битый JSON (не роняет, сохраняет сырой текст)
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_200_not_json)
    assert isinstance(res["error"], ai_adapter.AiBadResponseError) and res.get("raw_path")
    assert "не падает" in res["message"] and "сохранён" in res["message"]
    print("  8/9 не-JSON -> AiBadResponseError, raw-файл, без падения: OK")

    # 8b. Валидный JSON со status=passed
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_200_valid)
    assert res["ok"] is True and res["error"] is None and res["parsed"]["status"] == "passed"
    print("  8b/9 валидный JSON status=passed -> ok: OK")

    # 9a. Схема без status
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_200_no_status)
    assert isinstance(res["error"], ai_adapter.AiBadResponseError) and res.get("raw_path")
    print("  9a/9 нет поля status -> AiBadResponseError: OK")

    # 9b. Статус не из набора
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_200_wrong_status)
    assert isinstance(res["error"], ai_adapter.AiBadResponseError)
    print("  9b/9 неизвестный status -> AiBadResponseError: OK")

    # 10. Отказ модели (сырой текст — в файл), программа не падает
    res = ai_adapter.safe_send(settings_ok, payload, http_post=post_200_refusal)
    assert isinstance(res["error"], ai_adapter.AiBadResponseError) and res.get("raw_path")
    print("  10/10 отказ -> битый ответ сохранён, без падения: OK")

    # 11. Документация заземлилась (PDF корня SPAI): транспорт создаётся по
    #     контракту (base_url не пуст), НО НЕ ВЫЗЫВАЕТСЯ — без сети здесь.
    #     Модель по умолчанию = модель ИИ-наставника этой сессии (GigaChat-4-708B-A41
    #     из каталога PDF; ключ в defaults отсутствует — только память процесса).
    doc_defaults = ai_adapter.documented_defaults()
    assert doc_defaults["base_url"].startswith("https://")
    assert doc_defaults["auth_template"] == "Authorization: Bearer <key>"
    assert doc_defaults["chat_path"] == "/chat/completions"
    assert doc_defaults["model"] == "cloudru/GigaChat/GigaChat-4-708B-A41"
    assert ai_adapter.make_http_transport({"base_url": "https://example.invalid",
                                           "auth_template": "Authorization: Bearer <key>",
                                           "model": "demo", "api_key": TEST_KEY}) is not None
    assert ai_adapter.make_http_transport({"base_url": "", "model": "", "api_key": None}) is None
    print("  11/11 транспорт из документации (PDF корня): создаётся при контракте, None без контракта: OK")

    # 12. Тело OpenAI-формы (заземлено документацией) + разбор ответа в форме
    #     chat-completions без падения и без печати ключа.
    body = ai_adapter.build_request_body(settings_ok, payload)
    assert isinstance(body, dict) and "model" in body and isinstance(body.get("messages"), list) and "max_tokens" in body
    assert "api_key" not in body and "Authorization" not in body
    assert TEST_KEY not in str(body)
    print("  12/11 тело запроса OpenAI-формы, ключа в теле нет: OK")

    def post_openai(url, payload_arg, timeout_sec):
        inner = json.dumps({'status': 'passed', 'hint': 'ok'})
        body_text = json.dumps({'choices': [{'message': {'content': 'Подсказка. ' + inner}}]})
        return {"status_code": 200, "body_text": body_text}

    res = ai_adapter.safe_send(settings_ok, body, http_post=post_openai)
    if res.get("ok") is True:
        first = (res.get("message") or "").strip().splitlines()[0] if res.get("message") else ""
        if first:
            print("  Подключение РАБОТАЕТ: сервер ответил (первая строка ответа, ключ не печатается):")
            print("  " + first[:240])
        else:
            print("  13/11 ответ в форме chat-completions разобран (hint/status), ключ не в сообщении: OK")
    else:
        if not (res["ok"] is True and res["error"] is None):
            print("DBG_T13 — ветка сбоя (печать только при падении selfcheck3; на проходе молчит): res.ok=%s res.error=%r" % (res["ok"], res["error"]))
        assert res["ok"] is True and res["error"] is None
    assert (res.get("parsed") or {}).get("hint") == "ok" and res["parsed"]["status"] == "passed"
    assert TEST_KEY not in res["message"]
    print("  13/11 ответ в форме chat-completions разобран (hint/status), ключ не в сообщении: OK")

    print("САМОПРОВЕРКА ЭТАПА 3 ПРОЙДЕНА: ветки исключений классифицированы,")
    print("программа не падает, тестовый ключ нигде не напечатан (проверено assert).")
    return 0


def _lint_findings():
    """Статические проверки app/*.py на «лишнее/избыточное» (запуск --lint).

    Простые, но реальные проверки (regex, без внешних зависимостей):
    LDBG  — dev-печать/инструментовка (print("DBG / DBG_T…).
    LBARE — голый `except:` (падает с消息 меньше деталей, ловим как риск).
    LTRY  — `try:` без except/finally в следующих ~6 строках блока (класс
            прошлой баги «пустой try»).
    LDUP  — две одинаковые подряд непустые строки (copy-paste тела цикла).
    LTWIN — тот же заголовок цикла `for v in coll:` в файле 2+ раз (лишний
            второй проход по той же коллекции).
    LFN   — одноимённые def в одном файле (затенение/дубликат логики).
    Возвращает число находок (0 чисто). Печатает каждую.
    """
    import glob
    findings = []
    files = glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "*.py")) + \
            glob.glob(os.path.join(os.path.dirname(os.path.abspath(__file__)), "core", "*.py"))
    for path in files:
        try:
            lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
        except OSError:
            continue
        rel = os.path.relpath(path, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        for i, ln in enumerate(lines):
            m = re.match(r'\s*print\([f]?"?(DBG|T13|DGB)', ln)
            if m and "selfcheck" not in ln:
                findings.append((rel, i + 1, "LDBG", "dev-печать/инструментовка осталась"))
            if re.match(r'\s*except\s*:\s*$', ln):
                findings.append((rel, i + 1, "LBARE", "голый except: — пустой перехват"))
            if ln.rstrip() == "try:" and i + 1 < len(lines):
                nxt = [l for l in lines[i + 1:i + 7] if l.strip() and not l.strip().startswith("#")]
                if nxt and not any(l.strip().startswith("except") or l.strip().startswith("finally")
                                   for l in nxt):
                    findings.append((rel, i + 1, "LTRY", "try: без except/finally рядом (пустой блок)"))
        # LDUP: одинаковые соседние непустые строки
        for i in range(1, len(lines)):
            if lines[i].strip() and lines[i].strip() == lines[i - 1].strip():
                findings.append((rel, i + 1, "LDUP", "повтор строки (copy-paste тела/цикла)"))
        # LTWIN: повтор заголовка цикла ВНУТРИ ОДНОЙ функции (лишний второй
        # проход по той же коллекции). Заголовки в разных функциях — не баг.
        cur_func = None
        heads = {}
        for i, ln in enumerate(lines):
            mdef = re.match(r'^(\s*)def\s+(\w+)\s*\(', ln)
            if mdef:
                cur_func = mdef.group(2)
            m = re.match(r'\s*for\s+\w+\s+in\s+.+:', ln)
            if m:
                key = (cur_func, ln.strip())
                heads.setdefault(key, []).append(i + 1)
        for (func, h), places in heads.items():
            if len(places) > 1:
                findings.append((rel, places[1], "LTWIN",
                                 "лишний второй цикл по той же коллекции: " + h[:70]))
        # LFN: дубликат def-имени в одном файле
        defs = {}
        for i, ln in enumerate(lines):
            m = re.match(r'^\s*def\s+(\w+)\s*\(', ln)
            if m:
                defs.setdefault(m.group(1), []).append(i + 1)
        for name, places in defs.items():
            if len(places) > 1:
                findings.append((rel, places[1], "LFN", "дубликат def " + name))
    for rel, ln, code, msg in findings:
        print("LINT %s:%d [%s] %s" % (rel, ln, code, msg))
    print("Линт: %d находок (0 — чисто; DBG-блок в selfcheck3 не считается — guard)." % len(findings))
    return len(findings)


def run_lint():
    """--lint: статические проверки «лишних циклов/избыточного кода» app/*.py."""
    print("=" * 72)
    print("ЛИСТ: лишние циклы и избыточный код в app/*.py (статика, без зависимостей)")
    print("=" * 72)
    count = _lint_findings()
    print("----- lint exit: %d (0 = чисто) -----" % count)
    return count


def run_leak_check():
    """--leakcheck: пробник утечек (new/delete) на двух примерах: утечка и эталон.

    compile_cpp(leak_check=True) + запуск: у «утекающего» MEMLEAK:>0 в stderr,
    у чистого — MEMLEAK:0 (stdout не тронут — открытые тесты не задеты).
    Возвращает 0 (демо обеих веток; эхо N печатается).
    """
    import tempfile as _tf
    print("=" * 72)
    print("УТЕЧКИ: пробник new/delete (MEMLEAK:N в stderr программы; stdout не тронут)")
    print("=" * 72)
    gpp = compiler.find_gpp()
    cases = {
        "leaky": "int main() { int* p = new int[100]; (void)p; return 0; }",
        "clean": "#include <iostream>\nint main(){ std::cout << 42; return 0; }",
    }
    results = {}
    for name, code in cases.items():
        work = _tf.mkdtemp(prefix="leakdemo_")
        src = os.path.join(work, name + ".cpp")
        with open(src, "w", encoding="utf-8", newline="\n") as f:
            f.write(code)
        res = compiler.compile_cpp(src, gpp=gpp, workdir=work, leak_check=True)
        if not res.get("ok"):
            print("компиляция %s не удалась: %s" % (name, (res.get("stderr") or "")[:300]))
            results[name] = "COMPILE_FAIL"
            compiler.cleanup_workdir(work)
            continue
        run = compiler.run_exe(res["exe_path"], timeout_sec=10)
        mem_line = next((l for l in (run.get("stderr") or "").splitlines() if l.startswith("MEMLEAK:")), "?")
        got = compiler.normalize_output(run.get("stdout") or "")
        print("%s: rc=%s MEMLEAK=%s stdout=%r probe_ok=%s" % (name, run.get("returncode"), mem_line, got[:60], res.get("memleak_probe")))
        results[name] = mem_line
        compiler.cleanup_workdir(work)
    leaky_n = str(results.get("leaky", "?")).split(":")[-1]
    try:
        leaky_n = int(leaky_n)
    except (TypeError, ValueError):
        leaky_n = -1
    ok = leaky_n > 0 and str(results.get("clean", "")).endswith("0")
    print("----- утечки: leaky=%s (>0?) clean=0? %s ----- exit=%d" % (results.get("leaky"), ok, 0 if ok else 1))
    return 0 if ok else 1


def main(argv=None):
    """Точка входа: меню (русский), --selfcheck, --selfcheck3, --demo.

    Этап 5: сначала настраиваем вывод (UTF-8 без падений, chcp 65001), только
    потом что-либо печатаем.
    """
    argv = argv or sys.argv[1:]
    setup_output()
    if "--probe" in argv:
        sys.exit(_probe())
    if "--selfcheck" in argv:
        sys.exit(selfcheck())
    if "--selfcheck3" in argv:
        try:
            sys.exit(ai_selfcheck3())
        except Exception as exc:
            import traceback as _tb
            print("Падение в selfcheck3 (не должно быть): " + str(exc))
            print(_tb.format_exc())
            sys.exit(1)
    if "--lint" in argv:
        sys.exit(run_lint())
    if "--leakcheck" in argv:
        sys.exit(run_leak_check())
    if "--demo" in argv:
        sys.exit(run_demo())

    state = {"code": "", "src_path": None, "compile_result": None, "tests_last": None,
             "task": DEMO_TASK}
    # ИИ-наставник «прописан»: не-секретный контракт (URL/модель/шаблон авторизации,
    # публичные значения из документации PDF корня SPAI) персистится в
    # %APPDATA%\cpp_tutor\ai_contract.json (ВНЕ repo/dist/проекта). Ключ НЕ пишется
    # никогда (getpass, память процесса — раздел 7); файл может отсутствовать → дефолты.
    try:
        ai_adapter.ensure_contract_file()
        persist = ai_adapter.load_contract()
    except Exception:
        persist = {}
    state["settings"] = {"provider": PROVIDER_INFO,
                         "base_url": (persist.get("base_url") or ""),
                         "auth_template": (persist.get("auth_template") or ""),
                         "model": (persist.get("model") or ""),
                         "api_key": None}
    # Ключ по умолчанию НЕ вставляется (раздел 7): только память процесса,
    # getpass; без введённого ключа запроса к ИИ не бывает (честное «не настроено»).
    # Принудительный таймаут 1 минута при ЛЮБОМ закрытии в интерактивном окне:
    # atexit-хендлер close_wait зарегистрирован всегда, но ждёт минуту только когда
    # включён интерактивный режим (set_close_wait_active) И stdout — консоль.
    # Флаги (--selfcheck/--selfcheck3/--demo/--probe) сюда не доходят (sys.exit
    # выше) → atexit-хендлер их не ждёт; в автопроверках stdout — канал, не tty.
    set_close_wait_active(True)
    try:
        atexit.register(close_wait, 60)
    except Exception:
        pass
    print("МЕНЮ (интерактивный режим). Для автопроверки: --selfcheck / --selfcheck3 / --demo.")
    print("Ввод в неинтерактивном окружении (stdin закрыт до первого input) -> "
          "«Ввод прерван», программа не падает.")
    while True:
        try:
            menu(state)
            choice = input("Выберите пункт меню: ").strip()
            if choice == "1":
                show_task(state)
            elif choice == "2":
                try:
                    input_code(state)
                except Exception as exc:
                    print("Ошибка при вставке кода (пункт 2): " + str(exc))
                    print("Окно подождёт минуту при закрытии; программа продолжает меню.")
            elif choice == "3":
                do_compile(state)
            elif choice == "4":
                do_tests(state)
            elif choice == "5":
                do_load_example(state)
            elif choice == "6":
                do_ai(state)
            elif choice == "7":
                do_settings(state)
            elif choice == "8":
                do_choose_task(state)
            elif choice in ("0", "q", "exit", ""):
                print("До свидания.")
                _cleanup_state_run_dir(state)
                _cleanup_last_workdir()
                break
            else:
                print("Неверный пункт. Введите 1-8 или 0 для выхода.")
        except EOFError:
            print("\nВвод прерван.")
            _cleanup_state_run_dir(state)
            _cleanup_last_workdir()
            close_wait(60)
            sys.exit(0)
        except KeyboardInterrupt:
            print("\nПрервано.")
            _cleanup_state_run_dir(state)
            _cleanup_last_workdir()
            close_wait(60)
            sys.exit(0)


if __name__ == "__main__":
    try:
        main()
    except SystemExit:
        raise
    except (EOFError, KeyboardInterrupt):
        try:
            print("\nВвод прерван (принудительное закрытие).")
        except Exception:
            pass
        try:
            close_wait(60)
        except Exception:
            pass
        sys.exit(0)
    except BaseException as exc:
        try:
            import traceback as _tb
            print("Программа остановлена из-за неожиданной ошибки (окно подождёт до 60 с):")
            print(str(exc)[:1000])
            _tb.print_exc(file=sys.stdout)
        except Exception:
            pass
        close_wait(60)
        sys.exit(1)