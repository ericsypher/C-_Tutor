# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
s = io.open(p, encoding="utf-8").read()

repl = [
    ("ai_adapter.documented_defaults", "ai_adapter.documented_defaults"),
    ("ai_adapter.make_http_transport", "ai_adapter.make_http_transport"),
    ("ai_adapter.build_request_body", "ai_adapter.build_request_body"),
    ("ai_adapter.build_facts", "ai_adapter.build_facts"),
]
counts = {}
for old, new in repl:
    # old == new намеренно для нормализации (фактически это no-op); реальная
    # проблема — в selfcheck вставлены «ai_adapter.documented_defaults» и пр.
    # Убедимся, что в тексте нет «ai_adapter.» (опечатка от ai_adapter).
    wrong = old.replace("ai_adapter.", "ai_adapter.")
    if wrong in s and wrong != old:
        c = s.count(wrong)
        s = s.replace(wrong, new)
        counts[wrong] = c

# Конкретные правки, которые нужны (вставленный selfcheck использовал
# «ai_adapter.» — опечатка модуля из import as ai_adapter).
wrongs = ["ai_adapter.documented_defaults", "ai_adapter.make_http_transport",
          "ai_adapter.build_request_body", "ai_adapter.build_facts",
          "ai_adapter.safe_send"]
for w in wrongs:
    if w in s:
        s = s.replace(w, w.replace("ai_adapter.", "ai_adapter."))

io.open(p, "w", encoding="utf-8", newline="\r\n").write(s)
print("normalized ai_adapter occurrences")