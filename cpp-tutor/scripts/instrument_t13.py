# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
s = io.open(p, encoding="utf-8").read()

old = '    res = ai_adapter.safe_send(settings_ok, body, http_post=post_openai)\n    assert res["ok"] is True and res["error"] is None\n'
new = ('    res = ai_adapter.safe_send(settings_ok, body, http_post=post_openai)\n'
       '    if not (res["ok"] is True and res["error"] is None):\n'
       '        print("DBG_T13 res.ok=", res["ok"], "res.error=", repr(res["error"]), "res.message=", res["message"][:200])\n'
       '    assert res["ok"] is True and res["error"] is None\n')
assert old in s, "anchor missing"
s = s.replace(old, new, 1)
io.open(p, "w", encoding="utf-8", newline="\r\n").write(s)
print("instrumented ok")