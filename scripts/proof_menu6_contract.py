# -*- coding: utf-8 -*-
import io, subprocess
exe = r"C:\Users\lucha\SPAI\cpp-tutor\dist\cpp_tutor.exe"
seq = "8\n01\n2\n1\nint main(){return 0;}\n\n6\n0\n"
p = subprocess.run([exe], input=seq, capture_output=True, text=True,
                   encoding="utf-8", errors="backslashreplace",
                   cwd=r"C:\Users\lucha\SPAI\cpp-tutor\dist", timeout=90)
out = p.stdout or ""
io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\menu6_contract_empty_out.txt", "w", encoding="utf-8").write(out)
r = io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\menu6_contract_empty_result.txt", "w", encoding="utf-8")
r.write("RC=%d\nERR_EMPTY=%s\n" % (p.returncode, (p.stderr or "").strip() == ""))
import re
keys = ["настро", "пункте 7", "пункт 7", "foundation", "Bearer", "не выполн", "транспорта"]
found = [l for l in out.splitlines() if any(k in l.lower() for k in keys)]
r.write("MATCHES=%d\n" % len(found))
for l in found[:12]:
    r.write("  | " + l + "\n")
r.write("MENU_6_SHOWN=%s\n" % ("ИИ-наставник" in out))
r.write("CODE_SAVED=%s\n" % ("Код сохранён" in out))
r.write("GOODBYE=%s\n" % ("До свидания" in out))
r.close()
print("rc=%d matches=%d" % (p.returncode, len(found)))
for l in found[:12]:
    print("  |", l)