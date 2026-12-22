# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
lines = io.open(p, encoding="utf-8").read().splitlines(keepends=True)

# Найти строку 'def post_openai' внутри ai_selfcheck3 и заменить 3 строки тела.
start = None
for i, ln in enumerate(lines):
    if ln.strip() == "def post_openai(url, payload_arg, timeout_sec):":
        start = i
        break
assert start is not None
assert lines[start + 1].strip().startswith('return {"status_code": 200,')

new_block = [
    "    def post_openai(url, payload_arg, timeout_sec):\n",
    "        inner = json.dumps({'status': 'passed', 'hint': 'ok'})\n",
    "        body_text = json.dumps({'choices': [{'message': {'content': 'Подсказка. ' + inner}}]})\n",
    '        return {"status_code": 200, "body_text": body_text}\n',
]
lines[start:start + 3] = new_block

io.open(p, "w", encoding="utf-8", newline="\r\n").write("".join(lines))
print("post_openai rewritten via json.dumps")