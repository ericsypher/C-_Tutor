# -*- coding: utf-8 -*-
import sys
sys.path.insert(0, r"C:\Users\lucha\SPAI\cpp-tutor\app")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
import core.ai_adapter as a

body = '{"choices":[{"message":{"content":"x {\\"status\\":\\"passed\\",\\"hint\\":\\"ok\\"}"}}]}'
p, e, r = a.parse_and_validate(body)
print("PARSED", repr(p))
print("ERR", repr(e))

bb = a.build_request_body({"provider": "x", "base_url": "https://example.invalid",
                           "model": "demo", "api_key": "TEST-KEY-NOT-REAL"},
                          a.build_facts("условие", "int main(){}", {"ok": True}, [{"ok": 0, "total": 1}]))
print("BODY_KEYS", sorted(bb.keys()))
print("KEY_IN_BODY", ("api_key" in bb))

def fake(u, payload_arg, timeout_sec):
    return {"status_code": 200, "body_text": body}

res = a.safe_send({"provider": "x", "base_url": "https://example.invalid",
                   "model": "demo", "api_key": "TEST-KEY-NOT-REAL"}, bb, http_post=fake)
print("SAFE_OK", res["ok"], "ERR", repr(res["error"]))
print("HINT", (res.get("parsed") or {}).get("hint"))
print("STATUS", (res.get("parsed") or {}).get("status"))
print("KEY_IN_MSG", "TEST-KEY-NOT-REAL" in res["message"])

t = a.make_http_transport({"base_url": "https://example.invalid", "model": "demo",
                           "api_key": "TEST-KEY-NOT-REAL"})
print("TRANSPORT_NON_NONE", t is not None)
t_none = a.make_http_transport({"base_url": "", "model": "", "api_key": None})
print("TRANSPORT_NONE_WHEN_EMPTY", t_none is None)
print("DOC_DEFAULTS_URL", a.documented_defaults()["base_url"])
print("DOC_AUTH", a.documented_defaults()["auth_template"])