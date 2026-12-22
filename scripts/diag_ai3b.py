# -*- coding: utf-8 -*-
import sys, json
sys.path.insert(0, r"C:\Users\lucha\SPAI\cpp-tutor\app")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import core.ai_adapter as a

TEST_KEY = "TEST-KEY-NOT-REAL-DO-NOT-USE"
settings_ok = {"provider": "x", "base_url": "https://example.invalid",
               "model": "demo-model", "api_key": TEST_KEY}
payload = a.build_facts("условие", "int main(){}", {"ok": True}, [{"ok": 0, "total": 1}])

body = a.build_request_body(settings_ok, payload)
print("BODY", sorted(body.keys()))

def post_openai(url, payload_arg, timeout_sec):
    inner = json.dumps({'status': 'passed', 'hint': 'ok'})
    body_text = json.dumps({'choices': [{'message': {'content': 'Подсказка. ' + inner}}]})
    return {"status_code": 200, "body_text": body_text}

res = a.safe_send(settings_ok, body, http_post=post_openai)
print("RES_OK", res["ok"], "ERR", repr(res["error"]))
print("PARSED", res.get("parsed"))
print("MSG", res["message"][:120])
print("TEST_KEY_IN_MSG", TEST_KEY in res["message"])

try:
    assert res["ok"] is True and res["error"] is None
    assert (res["parsed"] or {}).get("hint") == "ok" and res["parsed"]["status"] == "passed"
    assert TEST_KEY not in res["message"]
    print("TEST13_PASS")
except AssertionError as e:
    print("TEST13_FAIL", repr(e))