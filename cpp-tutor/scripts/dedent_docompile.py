# -*- coding: utf-8 -*-
import io

p = r"C:\Users\lucha\SPAI\cpp-tutor\app\main.py"
lines = io.open(p, encoding="utf-8").read().splitlines(keepends=True)

start = end = None
for i, ln in enumerate(lines):
    if ln.lstrip().startswith("def do_compile(state):"):
        start = i
    if ln.lstrip().startswith("def _code_to_temp_src(code):") and ln[:1] != " ":
        end = i
        break
assert start is not None and end is not None, (start, end)

fixed = []
for ln in lines[start:end]:
    if ln.strip() and not ln.startswith(" ") and not ln.startswith("def "):
        ln = "    " + ln  # docstring/body back to +4 relative to def
    fixed.append(ln)

out = lines[:start] + fixed + lines[end:]
io.open(p, "w", encoding="utf-8", newline="\r\n").write("".join(out))
print("docstring re-indented +4", start, end)