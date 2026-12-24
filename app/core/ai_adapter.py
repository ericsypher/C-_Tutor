# -*- coding: utf-8 -*-
"""core/ai_adapter.py — обработка исключений Этапа 3 (подключение ИИ-наставника).

Принцип (раздел 7/9 инструкции C++ Tutor, «не выдумывай»):
- После чтения официальной документации (PDF «GigaChat API…» в корне SPAI,
  публикация 17.12.2026) контракт заземлён: OpenAI-совместимый интерфейс
  Evolution Foundation Models (Cloud.ru), базовый адрес
  https://foundation-models.api.cloud.ru/v1 + /chat/completions, авторизация
  «Authorization: Bearer <key>», тело — model + messages + max_tokens.
- Реального запроса НЕТ, пока студент не ввёл настройки в пункте 7 (ключ
  getpass, только память процесса): пустой base_url → транспорта нет → запроса
  нет, честное сообщение. Ключ в файлы/логи/.env/сборку/дочерние процессы и
  в вывод не попадает (только mask_key).
- Классификация сбоев — стандартная HTTP/JSON-семантика: 401/403 → авторизация,
  429 → лимит, 5xx/нет ответа → недоступен, тайм-аут/ConnectionError → сеть,
  не-JSON/нет полей → битый ответ (сырой текст во временный файл, без падения).
- Ответ модели принимаем в двух формах: внутренняя {status,hint} и форма
  OpenAI chat-completions {choices:[{message:{content}}]} (документация PDF).
"""

import json
import os
import tempfile

try:
    from . import http_post
except Exception:
    http_post = None

DOCUMENTED_DEFAULTS = {
    # Источник настроек «как у ИИ-наставника этой сессии» + код студента (OpenAI-
    # клиент): PDF «GigaChat API…» в корне SPAI (публикация 17.12.2026) для
    # базового адреса/пути/авторизации (раздел 7), а id модели и max_tokens —
    # из сниппета подключения (OpenAI(api_key=…, base_url=…), request
    # model="GigaChat/GigaChat-4-708B-A41", max_tokens=2500). Значения ПО
    # УМОЛЧАНИЮ для пункта 7 (студент переопределяет); не выдуманы; ключ в
    # defaults НЕ входит (по правилу раздела 7 только в память процесса).
    "base_url": "https://foundation-models.api.cloud.ru/v1",
    "auth_template": "Authorization: Bearer <key>",
    "chat_path": "/chat/completions",
    "model": "GigaChat/GigaChat-4-708B-A41",
    "max_tokens": 2500,
    "models_doc": ["GigaChat/GigaChat-4-708B-A41 (id из кода подключения, дефолт этой сессии)",
                   "cloudru/GigaChat/GigaChat-4-708B-A41 (полный id из opencode.json агента)",
                   "GigaChat-4-708B-A41 (каталог PDF)",
                   "GigaChat-4-37B-A3", "GigaChat3.5-432B-A28B (GigaChat 3.5 Ultra)",
                   "GigaChat-3-Pro", "GigaChat3-10B-A1.8B (GigaChat Lightning)"],
}

ALLOWED_STATUS = {"compile_error", "tests_failed", "passed", "needs_review"}


def documented_defaults():
    """Значения по умолчанию из PDF-документации (корень SPAI). Не выдумано."""
    return dict(DOCUMENTED_DEFAULTS)


def documented_models_text():
    return ", ".join(DOCUMENTED_DEFAULTS["models_doc"])


def _clean_key(key):
    """Очистить ключ от загрязнения ввода (CR/LF/tab/кавычки по краям) — память
    процесса; значение не печатается. Пустую строку возвращает пустой."""
    k = (key or "")
    return k.strip().strip('"').strip("'").translate({ord("\r"): None, ord("\n"): None, ord("\t"): None}).strip()


def _refresh_model(model):
    """Обновить устаревшие id моделей до рабочего дефолта сессии; пустое →
    документированный дефолт. Легаси-список из истории (не печатается)."""
    m = (model or "").strip()
    if not m:
        return DOCUMENTED_DEFAULTS["model"]
    low = m.lower()
    legacy = ("ai-sage/gigachat3.5-432b-a28b", "gigachat-4-708b-a41", "gigachat3.5-432b-a28b",
              "gigachat-4-708b-a41")
    if low in legacy:
        return DOCUMENTED_DEFAULTS["model"]
    return m


def fill_defaults(settings):
    """Заполнить пустые поля in-memory settings документированным контрактом
    (PDF SPAI + рабочий id модели из opencode.json агента) и сохранённым
    не-секретным контрактом из %APPDATA%/cpp_tutor/ai_contract.json
    (base_url, model, auth_template, chat_path, max_tokens). Ключ НЕ трогаем
    (только память процесса) и НЕ пишем. Возвращает тот же dict (изменённый).

    Зачем: пункт 7 инициализирует state.settings с пустым auth_template "";
    без заполнения пункта 7-6/6 в памяти нет заголовка Authorization → сервер
    отвечал бы 403 даже с валидным ключом. После fill_defaults заголовок
    «Authorization: Bearer <key>» синтезируется всегда, когда ключ непустой
    (см. http_post._auth_headers fallback).
    """
    st = settings or {}
    saved = {}
    try:
        cpath = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                             "cpp_tutor", "ai_contract.json")
        if os.path.exists(cpath):
            with open(cpath, "r", encoding="utf-8") as f:
                saved = json.load(f)
    except Exception:
        saved = {}

    def _pick(field):
        v = (st.get(field) or "").strip()
        if v:
            return v
        s = (saved.get(field) or "").strip()
        if s:
            return s
        return (DOCUMENTED_DEFAULTS.get(field) or "").strip()

    st.setdefault("base_url", "")
    st.setdefault("model", "")
    st.setdefault("auth_template", "")
    st.setdefault("chat_path", "")
    if not (st.get("base_url") or "").strip():
        st["base_url"] = _pick("base_url")
    if not (st.get("model") or "").strip():
        st["model"] = _refresh_model(_pick("model"))
    if not (st.get("auth_template") or "").strip():
        st["auth_template"] = _pick("auth_template") or DOCUMENTED_DEFAULTS["auth_template"]
    if not (st.get("chat_path") or "").strip():
        st["chat_path"] = _pick("chat_path")
    mt = st.get("max_tokens")
    if not mt:
        st["max_tokens"] = DOCUMENTED_DEFAULTS["max_tokens"]
    return st


# --- персистентность НЕсекретного контракта (ключ НИКОГДА не пишется) ---------
# Файл: %APPDATA%\cpp_tutor\ai_contract.json — ВНЕ repo/dist/проекта, только
# базовые URL/модель/шаблон авторизации (публичные значения из документации).
# api_key всегда вырезается (память процесса по разделу 7): ни файл, ни
# .env-семантика, ни сборка, ни дочерние процессы, ни вывод. Нет файла → дефолты.
_CONTRACT_DIR = os.path.join(os.environ.get("APPDATA") or os.path.expanduser("~"),
                             "cpp_tutor")
_CONTRACT_PATH = os.path.join(_CONTRACT_DIR, "ai_contract.json")


def default_contract():
    """Не-секретные документированные значения по умолчанию (PDF корня SPAI)."""
    d = documented_defaults()
    return {"base_url": d["base_url"], "model": d["model"],
            "auth_template": d["auth_template"], "chat_path": d["chat_path"],
            "max_tokens": d["max_tokens"]}


def _strip_key(contract):
    """Гарантия: в сохраняемом/загружаемом контракте ключа НЕТ (память процесса)."""
    return {k: v for k, v in (contract or {}).items() if k != "api_key"}


def ensure_contract_file():
    """Прописать не-секретный контракт «по умолчанию» (документированные URL /
    модель этой сессии / путь / шаблон Bearer <key>) в %APPDATA%\\cpp_tutor:
    если файла нет, он битый, или в нём пустые/старые дефолтные значения —
    применяем текущие документированные дефолты. Явную правку студента
    (валидный http URL, модель не равная прежнему дефолту, max_tokens>0)
    НЕ затираем. Ключ НЕ пишется никогда (whitelist без api_key).
    Возвращает путь (str) или None при ошибке.
    """
    path = _CONTRACT_PATH
    try:
        stored = {}
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8-sig") as f:
                    stored = json.load(f)
                if not isinstance(stored, dict):
                    stored = {}
            except (OSError, ValueError):
                stored = {}
        legacy_model = ("ai-sage/GigaChat3.5-432B-A28B", "GigaChat-4-708B-A41")
        d = default_contract()
        merged = dict(stored)
        for field in ("base_url", "model", "auth_template", "chat_path", "max_tokens"):
            val = stored.get(field)
            if field == "base_url" and isinstance(val, str) and val.strip() and \
                    (val.startswith("http://") or val.startswith("https://")):
                continue  # явный валидный URL студента не трогаем
            if field == "model" and isinstance(val, str) and val.strip() and val.strip() != legacy_model:
                continue  # явная модель студента не трогаем (легаси-артефакт обновляем)
            if field == "max_tokens" and isinstance(val, int) and val > 0:
                continue
            merged[field] = d.get(field)
        merged = _strip_key(merged)
        payload = {k: v for k, v in merged.items() if k in
                   ("base_url", "model", "auth_template", "chat_path", "max_tokens")}
        if payload == {k: v for k, v in stored.items() if k in payload} and os.path.isfile(path):
            return path  # уже совпадает — не переписываем файл
        os.makedirs(_CONTRACT_DIR, exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return path
    except OSError:
        return None


def load_contract(merge_defaults=True):
    """Прочитать не-секретный контракт из %APPDATA% (ключ игнорируется всегда).

    Возвращает dict (валидные непустые поля; при merge_defaults — поверх
    документированных значений; не-http base_url отбрасывается → дефолт).
    Файл без ключа по построению (_strip_key применяется и на запись).
    """
    contract = default_contract() if merge_defaults else {}
    try:
        with open(_CONTRACT_PATH, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data = _strip_key(data)
            for field in ("base_url", "model", "auth_template", "chat_path"):
                val = data.get(field)
                if isinstance(val, str) and val.strip():
                    contract[field] = val.strip()
            if isinstance(data.get("max_tokens"), int):
                contract["max_tokens"] = data["max_tokens"]
    except (OSError, ValueError):
        pass
    if merge_defaults:
        base = contract.get("base_url") or ""
        if not (base.startswith("http://") or base.startswith("https://")):
            contract["base_url"] = default_contract()["base_url"]
    return contract


def save_contract(contract):
    """Сохранить НЕ-секретный контракт в %APPDATA% (ключ вырезается всегда).

    Возвращает ok. Не пишет при пустом результате (нет файла → дефолты).
    """
    clean = _strip_key(contract or {})
    payload = {k: v for k, v in clean.items() if k in
               ("base_url", "model", "auth_template", "chat_path", "max_tokens")}
    if not payload:
        return False
    try:
        os.makedirs(_CONTRACT_DIR, exist_ok=True)
        with open(_CONTRACT_PATH, "w", encoding="utf-8", newline="\n") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        return True
    except OSError:
        return False


# --- иерархия исключений Этапа 3 (понятные сообщения, без ключа) -------------

class AiError(Exception):
    """Базовый сбой подключения/ответа (показывается студенту без падения)."""


class AiConfigError(AiError):
    """Не настроено: пустой базовый URL/модель/ключ, нет HTTP-слоя, нет сети
    в принципе. Объясняет, что ввести в пункте 7 (раздел 7)."""


class AiNetworkError(AiError):
    """Нет интернета, тайм-аут, соединение сброшено (раздел 5, критерий 9)."""


class AiAuthError(AiError):
    """401/403: неверный ключ/проект/авторизация (не печатаем значение ключа)."""


class AiLimitError(AiError):
    """429/лимит расходов/квоты — у провайдера, не у программы."""


class AiUnavailableError(AiError):
    """5xx, модель не найдена/отозвана, пустой ответ от шлюза."""


class AiBadResponseError(AiError):
    """Ответ не JSON или нет обязательного поля status/choices (раздел 9):
    сохраняем сырой текст ответа во временный файл, программу не роняем."""


class AiSafetyRefusal(AiError):
    """Модель вернула отказ/политику вместо ответа (сырой текст сохраняем)."""


def mask_key(key):
    """Не печатать ключ: только «задан/не задан» и длина (раздел 7 п. 3)."""
    if not key:
        return "не задан"
    return "задан (в памяти процесса, длина %d символов)" % len(key)


def _scan_key_holder(obj):
    """Найти ключ в dict-узле (варианты имён полей). Только память процесса."""
    if not isinstance(obj, dict):
        return None
    for ak in ("apiKey", "api_key", "key", "token", "access_token", "apikey"):
        v = obj.get(ak)
        if isinstance(v, str) and v.strip():
            return v.strip()
    return None


def _apply_json_data(data, source_label):
    """Применить распарсенный объект настроек (из файла ИЛИ вставленного текста)
    к контракту: не-секретные поля base_url/model/auth_template/chat_path/
    max_tokens → patch (пишутся в файл-контракт), api_key (в т.ч. вложенный
    provider.*.options.apiKey/options.api_key и алианты token/key/access_token/
    apikey/apiKey) → mem_key ТОЛЬКО в память процесса (в файл-контракт/вывод не
    попадает — whitelist в save_contract). data — уже dict. Значение ключа не
    эхо в сообщениях (в JSON может лежать ключ). Возвращает (ok, msg, patch, mem_key).
    """
    patch = {}
    mem_key = None
    if not isinstance(data, dict):
        return False, "JSON настроек должен быть объектом {...}, найдено: " + type(data).__name__, patch, mem_key
    for field in ("base_url", "model", "auth_template", "chat_path"):
        val = data.get(field)
        if isinstance(val, str) and val.strip():
            patch[field] = val.strip()
    mt = data.get("max_tokens")
    if isinstance(mt, int) and mt > 0:
        patch["max_tokens"] = mt
    key = data.get("api_key")
    key = _scan_key_holder(data) or None
    if not key:
        provider = data.get("provider")
        if isinstance(provider, dict):
            for sub in provider.values():
                if isinstance(sub, dict):
                    key = _scan_key_holder(sub.get("options")) or _scan_key_holder(sub) or None
                    if key:
                        break
    if isinstance(key, str) and key.strip():
        mem_key = _clean_key(key.strip())  # только память процесса; в контракт/файл/вывод не идёт
    msg_parts = []
    burl = patch.get("base_url", "")
    if burl and not (burl.startswith("http://") or burl.startswith("https://")):
        msg_parts.append("base_url не http(s) — проверьте формат (из документации провайдера).")
    loaded = [k for k in ("base_url", "model", "auth_template", "chat_path", "max_tokens") if k in patch]
    if mem_key:
        msg_parts.append("ключ из JSON принят в память процесса (в файлы/контракт не пишется, в сообщениях не виден).")
    if not loaded and not mem_key:
        return False, "JSON не содержит ни одного известного поля (base_url/model/auth_template/chat_path/max_tokens/api_key).", patch, mem_key
    msg_parts.insert(0, "Настройки загружены из " + source_label + " (поля: " + ", ".join(loaded or ["—"]) + ").")
    return True, " ".join(msg_parts), patch, mem_key


def load_settings_json(path, base_dir=None):
    """Загрузить настройки подключения к ИИ из JSON-файла (пункт 7 меню).

    Принимаются не-секретные поля контракта: base_url, model, auth_template,
    chat_path, max_tokens — и отдельно api_key, который берётся ТОЛЬКО в память
    процесса (mask_key в сообщениях; в файл-контракт не пишется никогда —
    whitelist в save_contract; в вывод не попадает). Файл пользователя на его
    машине — это его выбор; значение в память — то же правило раздела 7, что и
    getpass.

    Возвращает (ok, сообщение, patch_dict, mem_key_or_None):
    - нет файла / не JSON / не dict → (False, понятное сообщение, {}, None)
      БЕЗ падения и без эха содержимого файла (в нём может быть ключ);
    - base_url не http(s) → принимаем как введено, но сообщение предупреждает.
    Пустой файл/пустые значения не перезаписывают текущие настройки.
    """
    patch = {}
    mem_key = None
    try:
        p = os.path.abspath(os.path.join(base_dir or os.getcwd(), path))
    except Exception:
        p = path
    if not os.path.isfile(p):
        return False, "Файл настроек не найден: " + str(p), patch, mem_key
    try:
        with open(p, "r", encoding="utf-8-sig", errors="replace") as f:
            data = json.load(f)
    except (OSError, ValueError) as exc:
        return False, "Файл не является валидным JSON (содержимое не показывается — " \
                      "там может быть ключ): " + type(exc).__name__, patch, mem_key
    return _apply_json_data(data, "файла: " + str(p))


def load_settings_json_text(text, base_dir=None):
    """Загрузить настройки подключения к ИИ из ВСТАВЛЕННОГО JSON-текста
    (пункт 7 меню, «вставить JSON»; текст, не путь). Те же правила, что у
    load_settings_json: не-секретные поля → patch (файл-контракт), api_key
    (плоский и вложенный provider.*.options.apiKey) → только в память процесса,
    содержимое не эхо в сообщениях (в нём может быть ключ), пустое/не-JSON/не
    dict → понятное сообщение без падения. base_dir не используется (текст)."""
    patch = {}
    mem_key = None
    if not isinstance(text, str) or not text.strip():
        return False, "Вставлен пустой текст — нечего загружать.", patch, mem_key
    try:
        data = json.loads(text.strip())
    except (ValueError, TypeError) as exc:
        return False, "Вставленный текст не является валидным JSON (содержимое не " \
                      "показывается — там может быть ключ): " + type(exc).__name__, patch, mem_key
    return _apply_json_data(data, "вставленного JSON-текста")


def validate_url_text(url):
    """Проверка только формата базового URL (пункт 7, шаг 3): непусто и
    http(s)://. Не требует ключа — URL/модель/шаблон сохраняются в файл-контракт
    без ключа (ключ остаётся в памяти процесса, шаг 1)."""
    u = (url or "").strip()
    if not u:
        return False, "Базовый URL не введён (пункт 7, шаг 3)."
    if not (u.startswith("http://") or u.startswith("https://")):
        return False, "Базовый URL должен начинаться с http:// или https:// (введите в пункте 7)."
    return True, "Базовый URL принят: " + u


def validate_settings(settings):
    """Проверить, что введено минимально необходимое (значения из пункта 7
    меню; значения по умолчанию — из PDF-документации корня SPAI, не выдуманы).

    Формат URL/заголовка не проверяем содержательно (раздел 7) — только
    непустоту и http(s):// для URL. Ключ обязателен для реального запроса
    (непустой). Клиент НЕ гадает, «похож ли ключ на ключ» — решение об
    авторизации принимает сервер ответом 401/403 при живой отправке. Поэтому
    ветки «ключ похож на placeholder» в программе НЕТ и такого текста нет:
    реальный (не пустой) ключ всегда принимается и уходит в заголовок
    авторизации. Возвращает (ok, сообщение без внешнего префикса).
    """
    st = settings or {}
    missing = []
    if not (st.get("base_url") or "").strip():
        missing.append("базовый URL API (пункт 7; по умолчанию из документации: "
                       "https://foundation-models.api.cloud.ru/v1)")
    if not (st.get("model") or "").strip():
        missing.append("название модели (пункт 7; по умолчанию уже прописано: "
                       "GigaChat-4-708B-A41, как у ИИ-наставника этой сессии)")
    if not (st.get("api_key") or "").strip():
        missing.append("API-ключ (пункт 7: ввод скрытый, в памяти процесса)")
    if missing:
        return False, "не настроено: " + "; ".join(missing) + "."
    if not ((st.get("base_url") or "").startswith("http://") or (st.get("base_url") or "").startswith("https://")):
        return False, "Базовый URL должен начинаться с http:// или https:// (введите в пункте 7)."
    return True, "Настройки заполнены (URL/модель/ключ заданы)."


def make_http_transport(settings):
    """Внедряемый реальный транспорт (Этап 3, stdlib urllib, http_post.py).

    Возвращает callable (base_url_passed, payload, timeout_sec) для safe_send
    либо None, если контракт не введён (пустой base_url) — тогда запроса нет и
    честное сообщение. Замыкание держит settings (в т.ч. api_key и
    auth_template с подставленным <key>) в памяти процесса; в env не кладётся.
    """
    if not settings or not (settings.get("base_url") or "").strip():
        return None
    try:
        from .http_post import make_http_post
    except Exception:
        return None
    return make_http_post(settings)


def build_facts(task_text, code, compile_out, tests_summary, local_checks=None):
    """Что передаём модели как ФАКТЫ (раздел 9): условие, код студента,
    реальный вывод компиляции, сводка тестов + локальные производные проверки
    (только ПОДСЧЁТЫ вхождений в тексте и строка пробника утечек — честные
    индикаторы, не диагноз; диагноз делает наставник). Ключа в payload нет.
    """
    return {"task": (task_text or "")[:4000],
            "student_code": (code or "")[:20000],
            "compile": {"ok": bool(compile_out and compile_out.get("ok")),
                        "stderr": (compile_out.get("stderr") or "")[:4000]},
            "tests": tests_summary or [],
            "local_checks": local_checks or {},
            "ask": ("Найди стандартные ошибки и дай короткие рекомендации (1-6 предложений, "
                    "без полного решения): 1) УТЕЧКИ ПАМЯТИ C++: new/new[] без парного "
                    "delete/delete[] на каждой ветке (включая return/цикл/исключение), "
                    "неверная форма delete, отсутствующий delete после использования; "
                    "2) НЕНУЖНЫЕ СТРОКИ: мёртвый/недостижимый код, неиспользуемые переменные "
                    "и include, дублирующиеся проверки, пустые блоки; "
                    "3) ЛИШНИЕ ШАГИ В КОНСТРУКЦИЯХ: повторный проход по той же коллекции, "
                    "цикл там, где достаточно прямого обращения/формулы, лишние копии/конверсии, "
                    "while(true)+break вместо простого условия. Выведи строго JSON одной строкой "
                    "{\"status\": \"passed\"|\"needs_review\"|\"compile_error\"|\"tests_failed\", "
                    "\"hint\": \"строка/фрагмент, почему, как исправить коротко\"}. "
                    "Если всё чисто — status passed и hint с одной фразой.")}


def build_request_body(settings, facts):
    """Тело запроса провайдеру — форма OpenAI Chat Completions, заземлённая
    документацией (PDF корня SPAI, 17.12.2026): model + messages + max_tokens;
    POST <base_url>/chat/completions (путь добавляет http_post.build_request).
    Ключа в теле НЕТ (только заголовок авторизации из памяти процесса).
    """
    model = (settings.get("model") or DOCUMENTED_DEFAULTS["model"] or "").strip()
    max_toks = int(settings.get("max_tokens") or DOCUMENTED_DEFAULTS["max_tokens"] or 600)
    system = ("Ты — локальный наставник по C++ у студента. Ниже — ФАКТЫ "
              "(условие задачи, код студента, вывод компиляции, результат "
              "открытых тестов, локальные проверки-вхождения). По ним (см. поле ask) "
              "ищи стандартные ошибки и дай короткую рекомендацию (1-6 предложений, "
              "не решение целиком): 1) УТЕЧКИ ПАМЯТИ C++: new/new[] без парного "
              "delete/delete[] на каждой ветке (return/цикл/исключение), неверная "
              "форма delete, отсутствующий delete; 2) НЕНУЖНЫЕ СТРОКИ: мёртвый код, "
              "неиспользуемые переменные/include, дубли проверок, пустые блоки; "
              "3) ЛИШНИЕ ШАГИ В КОНСТРУКЦИЯХ: повторный проход по той же коллекции, "
              "цикл вместо прямого обращения/формулы, лишние копии/конверсии, "
              "while(true)+break вместо простого условия. В конце верни строго JSON "
              "одной строкой: {\"status\": \"passed\"|\"needs_review\"|\"compile_error\""
              "|\"tests_failed\", \"hint\": \"строка/фрагмент, почему, как исправить "
              "коротко\"}. Статус: compile_error если компиляция не удалась; "
              "tests_failed если есть проваленные тесты и компиляция ОК; passed "
              "если всё чисто; иначе needs_review.")
    facts_text = ("Задача: %s\n\nКод студента (первые 20000 знаков):\n%s\n\n"
                  "Компиляция: ok=%s\n%s\n\nОткрытые тесты: %s\n\nЛокальные проверки: %s\n\n%s"
                  % (facts.get("task") or "", facts.get("student_code") or "",
                     facts.get("compile", {}).get("ok"),
                     (facts.get("compile", {}).get("stderr") or "")[:4000],
                     facts.get("tests") or [], facts.get("local_checks") or {},
                     facts.get("ask") or ""))
    user = ("Факты выше. Дай короткую подсказку по делу и в конце — JSON со "
            "status и hint (одной строкой).")
    return {"model": model,
            "messages": [{"role": "system", "content": system},
                         {"role": "user", "content": facts_text + "\n\n" + user}],
            "max_tokens": max_toks}


# Обратная совместимость вызовов: старое имя = факты.
build_payload = build_facts


def save_raw_to_temp(text):
    """Сохранить сырой ответ модели (битый JSON/отказ) во временный файл.

    Возвращает путь к файлу или None (не роняем: OSError глотаем).
    """
    try:
        fd, path = tempfile.mkstemp(prefix="cpp_tutor_ai_raw_", suffix=".txt",
                                    dir=tempfile.gettempdir())
        with os.fdopen(fd, "w", encoding="utf-8", errors="backslashreplace") as f:
            f.write(text or "")
        return path
    except OSError:
        return None


def _classify_http(result):
    """Классификация стандартного HTTP-ответа (коды общие, не провайдерные)."""
    try:
        status = int(result.get("status_code", 0) or 0)
    except (TypeError, ValueError):
        status = 0
    body_l = ((result.get("body_text") or "")).lower()
    if status in (401, 403):
        return AiAuthError
    if status == 429 or status == 402 or ("insufficient" in body_l) or ("insufficient_quota" in body_l) \
            or ("balance" in body_l and "insufficient" in body_l):
        return AiLimitError
    if status >= 500 or status == 0:
        return AiUnavailableError
    return None


def parse_and_validate(body_text):
    """Разобрать JSON и проверить схему ответа (раздел 9). Принимает две формы:
    внутреннюю {status, hint} и форму OpenAI chat-completions
    {choices:[{message:{content}}]} (документация PDF). Возвращает
    (parsed: dict|None, error: AiError|None, raw_text: str).
    """
    raw = body_text or ""
    if not raw.strip():
        return None, AiUnavailableError("Пустой ответ от API/модели."), raw
    try:
        parsed = json.loads(raw)
    except (ValueError, TypeError) as exc:
        return None, AiBadResponseError(
            "Ответ модели не является корректным JSON (%s). Сырой текст сохранён "
            "во временный файл (см. путь ниже) — программа не падает." % exc), raw
    if not isinstance(parsed, dict):
        return None, AiBadResponseError("Ответ модели — не объект (ожидался JSON со статусом)."), raw
    if isinstance(parsed.get("choices"), list) and parsed["choices"]:
        content = (parsed["choices"][0].get("message") or {}).get("content") or ""
        inner = {}
        status = None
        block = content
        start = content.rfind("{")
        if start != -1:
            block = content[start:]
        try:
            inner = json.loads(block)
        except Exception:
            inner = {}
        if isinstance(inner, dict):
            status = inner.get("status")
            hint = inner.get("hint") or ""
        else:
            hint = ""
        if status not in ALLOWED_STATUS:
            status = "needs_review"
        if not hint:
            hint = content
        merged = {"status": status, "hint": hint}
        return merged, None, raw
    status = parsed.get("status")
    if status not in ALLOWED_STATUS:
        return None, AiBadResponseError(
            "В ответе модели нет допустимого поля status (%s). Сырой текст сохранён "
            "во временный файл — программа не падает." % (sorted(ALLOWED_STATUS))), raw
    return parsed, None, raw


def safe_send(settings, payload, http_post=None, timeout_sec=30):
    """Безопасная отправка (Этап 3) с реальным транспортом из настроек (пункт 7).

    http_post — внедряемая функция (тесты/selfcheck): (base_url, payload,
    timeout_sec) -> {"status_code": int, "body_text": str} | может raise.
    В UI (menu пункт 6/7-4) вместо неё передаётся make_http_transport(settings):
    пустой base_url → None → запроса нет (честное сообщение); введённый контракт
    → настоящий urllib POST на <base_url>/chat/completions (раздел 7 + PDF корня).
    Возвращает dict: ok, parsed, error, raw_path, message (без ключа).
    """
    settings = settings or {}
    ok_cfg, cfg_msg = validate_settings(settings)
    if not ok_cfg:
        return {"ok": False, "parsed": None, "error": AiConfigError(cfg_msg),
                "raw_path": None, "message": cfg_msg + " Запросы к провайдеру не выполняются."}
    if http_post is None:
        msg = ("Запрос не выполняется: HTTP-слой не подключён (пустой контракт в "
               "пункте 7 — базовый URL не введён). Введите настройки в пункте 7 "
               "(документация: PDF «GigaChat API…» в корне SPAI; базовый адрес и "
               "авторизация — из документа, не из памяти).")
        return {"ok": False, "parsed": None, "error": AiConfigError(msg),
                "raw_path": None, "message": msg}
    try:
        result = http_post(settings["base_url"], payload, timeout_sec)
    except (TimeoutError, ConnectionError, OSError) as exc:
        cls = AiNetworkError
        msg = ("Сетевой сбой при обращении к API: %s. Проверьте интернет и "
               "повторите позже." % (exc,))
        return {"ok": False, "parsed": None, "error": cls(msg), "raw_path": None,
                "message": msg}
    except Exception as exc:
        msg = ("Неожиданный сбой HTTP-слоя: %s. Программа не падает." % exc)
        return {"ok": False, "parsed": None, "error": AiError(msg), "raw_path": None,
                "message": msg}

    cls = _classify_http(result)
    sc = result.get("status_code")
    if cls is AiAuthError:
        msg = ("Ошибка авторизации (HTTP %s). Проверьте API-ключ/проект — ключ "
               "вводится в пункте 7 (ввод скрытый), значение в логах не "
               "показывается." % (sc,))
        return {"ok": False, "parsed": None, "error": cls(msg), "raw_path": None,
                "message": msg, "status_code": sc}
    if cls is AiLimitError:
        body_l = ((result.get("body_text") or "")).lower()
        if sc == 402 or "insufficient" in body_l or "balance" in body_l or "quota" in body_l:
            msg = ("Сервер отвечает (подключение и авторизация работают), но у ключа "
                   "нет баланса/квоты на эту модель (HTTP %s: %s). Запросы и расходы — "
                   "на стороне учётной записи ключа (раздел 7 «Кто оплачивает запросы»); "
                   "введите ключ с балансом (пункт 7-1 или файл 7-7)."
                   % (sc, (result.get("body_text") or "")[:80].replace("\n", " ").strip()))
        else:
            msg = ("Лимит/квота провайдера (HTTP %s). Запросы и расходы относятся к "
                   "учётной записи студента (раздел 7 «Кто оплачивает запросы»)." % (sc,))
        return {"ok": False, "parsed": None, "error": cls(msg), "raw_path": None,
                "message": msg, "status_code": sc}
    if cls is AiUnavailableError:
        msg = ("API/модель недоступны (HTTP %s). Повторите позже; название модели "
               "проверьте по документации провайдера." % (sc,))
        return {"ok": False, "parsed": None, "error": cls(msg), "raw_path": None,
                "message": msg, "status_code": sc}

    parsed, err, raw = parse_and_validate(result.get("body_text") or "")
    if err is not None:
        path = save_raw_to_temp(raw)
        hint = "Сохранено: " + path if path else "Не удалось сохранить сырой текст."
        msg = err.args[0] + " " + hint
        return {"ok": False, "parsed": parsed, "error": err, "raw_path": path,
                "message": msg}
    return {"ok": True, "parsed": parsed, "error": None, "raw_path": None,
            "message": "Ответ модели принят (status: %s)." % parsed.get("status")}