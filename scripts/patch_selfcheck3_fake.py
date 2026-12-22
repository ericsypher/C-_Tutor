# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
s = io.open(p, encoding="utf-8").read()

# 1) добавить import json (нужен для построения OpenAI-формы тела в selfcheck3)
if "import getpass\n" in s and "import json\n" not in s:
    s = s.replace("import getpass\n", "import getpass\nimport json\n", 1)

# 2) заменить фейковый post_openai на построение тела через json.dumps (без
#    литеральных бэкслешей — иначе парсер не разворачивает внутренний JSON)
old_fake = ('    def post_openai(url, payload_arg, timeout_sec):\n'
            '        return {"status_code": 200,\n'
            '                "body_text": \'{"choices":[{"message":{"content":"Подсказка. {\\"status\\":\\"passed\\",\\"hint\\":\\"ok\\"}"}}]}\'}\n')
new_fake = ('    def post_openai(url, payload_arg, timeout_sec):\n'
            '        inner = json.dumps({"status": "passed", "hint": "ok"})\n'
            '        body_text = json.dumps({"choices": [{"message": {"content": "Подсказка. " + inner}}]})\n'
            '        return {"status_code": 200, "body_text": body_text}\n')
assert old_fake in s, "fake not found"
s = s.replace(old_fake, new_fake, 1)

io.open(p, "w", encoding="utf-8", newline="\r\n").write(s)
print("selfcheck3 fake patched, json imported:", "import json" in s)