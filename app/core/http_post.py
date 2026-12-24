# -*- coding: utf-8 -*-
"""core/http_post.py — реальный HTTP-транспорт Этапа 3 (stdlib urllib).

Контракт запроса НЕ зашит и НЕ выдуман (раздел 7 инструкции C++ Tutor).
Он заземлён на официальную документацию — PDF «GigaChat API: как подключить,
получить ключ и использовать в приложениях.pdf» в корне SPAI (публикация
17.12.2026): OpenAI-совместимый интерфейс Evolution Foundation Models
(Cloud.ru). Базовый адрес и путь — из документа, не из памяти:

    base_url  = https://foundation-models.api.cloud.ru/v1   (значение по
                умолчанию пункта 7; студент переопределяет в пункте 7)
    путь      = /chat/completions  (build_request добавляет, если его нет)
    авторизация = «Authorization: Bearer <key>» — пример из cURL в PDF
                (auth_template пункта 7; <key> подставляется из ключа в
                памяти процесса; в файлы/логи/сборку/вывод ключ не пишется)
    тело      = OpenAI Chat Completions: model + messages + max_tokens

Вызывается только когда пользователь реально ввёл настройки (пункт 7) и
пункт 6/проверка подключения строит транспорт — пустой base_url = make_http_post
возвращает None → safe_send честно «не настроено», сеть не выдумывается.
Возвращает {"status_code", "body_text"} на HTTP-уровне; транспортные сбои
(тайм-аут, отказ соединения, DNS) ПРОБИВАЮТСЯ как исключения
(TimeoutError/ConnectionError/OSError) — их классифицирует safe_send
(ai_adapter.py), программа не падает, ключ не печатается.
"""

import json
import urllib.request
import urllib.error

DEFAULT_TIMEOUT_SEC = 30

# Значения по умолчанию из PDF-документации корня SPAI (не выдуманы).
DOCUMENTED_BASE_URL = "https://foundation-models.api.cloud.ru/v1"
DOCUMENTED_AUTH_TEMPLATE = "Authorization: Bearer <key>"
CHAT_COMPLETIONS_PATH = "/chat/completions"


def _clean_key(key):
    """Убрать из ключа загрязнение ввода (CR/LF/tab/пробелы по краям), которое
    при подстановке в заголовок даёт «Bearer <key>\\r» и сервер отвечает 403.
    Ключ не печатается. Возвращает очищенную строку (пустую, если пусто)."""
    k = (key or "")
    k = k.strip().strip('"').strip("'")
    k = k.translate({ord("\r"): None, ord("\n"): None, ord("\t"): None})
    return k.strip()


def _auth_headers(settings):
    """Строки авторизации из auth_template (пункт 7 меню), с запасным вариантом.

    Пусто по умолчанию не отдаётся: если ключ в памяти есть, а заголовок
    авторизации auth_template не дал (пустой/потерянный шаблон в памяти),
    синтезируется документированный формат из cURL PDF «Authorization: Bearer
    <key>» — иначе сервер отвечает 403 даже с верным ключом. <key> заменяется
    из памяти процесса (в файлы/логи не пишется); ключ и итоговое значение
    очищаются от контрольных символов (вызывало 403 как «Bearer <key>\\r»).
    """
    tpl = (settings.get("auth_template") or "").strip()
    key = _clean_key(settings.get("api_key"))
    headers = {}
    if tpl:
        for line in tpl.splitlines():
            if ":" not in line:
                continue
            name, _, value = line.partition(":")
            name = name.strip()
            value = _clean_key(value.strip().replace("<key>", key if key else ""))
            if name:
                headers[name] = value
    has_auth = any(n.lower() == "authorization" for n in headers)
    if not has_auth and key:
        headers["Authorization"] = "Bearer " + key
    return headers


def build_request(settings, payload, timeout_sec=DEFAULT_TIMEOUT_SEC):
    """Собрать urllib.Request (без сети). Путь /chat/completions добавляется
    к base_url, если его там ещё нет (контракт из PDF). payload — dict тела
    OpenAI-формы (ai_adapter.build_request_body); JSON-сериализация здесь.
    Возвращает (request_obj, url) либо (None, причина) при невалидном контракте.
    """
    base = (settings.get("base_url") or "").strip()
    if not base:
        return None, "не настроено: пустой базовый URL (пункт 7)"
    if not (base.startswith("http://") or base.startswith("https://")):
        return None, "базовый URL должен начинаться с http:// или https://"
    url = base
    if CHAT_COMPLETIONS_PATH not in url:
        url = url.rstrip("/") + CHAT_COMPLETIONS_PATH
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url=url, data=body, method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    req.add_header("Accept", "application/json")
    for name, value in _auth_headers(settings).items():
        req.add_header(name, value)
    return req, url


def http_post(settings, payload, timeout_sec=DEFAULT_TIMEOUT_SEC):
    """Реальный POST (urllib). Только по введённому пользователем контракту.

    Возвращает {"status_code": int, "body_text": str} на HTTP-ответе.
    Транспортные сбои пробрасываются исключениями -> классификатор safe_send.
    """
    req, url = build_request(settings, payload, timeout_sec)
    if req is None:
        raise ConnectionError(url or "не настроено: пустой базовый URL")
    try:
        with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
            body = resp.read().decode("utf-8", errors="backslashreplace")
            return {"status_code": resp.status, "body_text": body}
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", errors="backslashreplace")
        return {"status_code": e.code, "body_text": body}
    except urllib.error.URLError as e:
        reason = str(getattr(e, "reason", "") or "")
        if "timed out" in reason.lower() or "timeout" in reason.lower():
            raise TimeoutError("тайм-аут HTTP: " + reason) from e
        raise ConnectionError("сеть/URL: " + reason) from e
    except OSError as e:
        raise ConnectionError("сеть: " + str(e)) from e


def make_http_post(settings):
    """Фабрика для safe_send: None, если контракт пустой (запроса не будет).

    Возвращает callable (base_url_passed, payload, timeout_sec) ->
    {"status_code","body_text"}. Замыкание держит settings (в т.ч. api_key и
    auth_template с подставленным <key>) в памяти процесса; base_url_passed
    игнорируется (validate_settings уже проверил http(s)://; URL хранит
    замыкание). Ключ в файлы/логи не пишется, заголовки не печатаются.
    """
    base = (settings.get("base_url") or "").strip()
    if not base:
        return None
    captured = dict(settings)

    def transport(base_url_passed, payload, timeout_sec=DEFAULT_TIMEOUT_SEC):
        return http_post(captured, payload, timeout_sec=timeout_sec)

    return transport