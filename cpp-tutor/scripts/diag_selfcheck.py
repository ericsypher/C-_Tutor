# -*- coding: utf-8 -*-
import io, subprocess, sys

out = io.open(r"C:\Users\lucha\SPAI\cpp-tutor\diag_selfcheck.txt", "w", encoding="utf-8", errors="replace")
for flag in ["--selfcheck", "--selfcheck3", "--demo", "--probe"]:
    try:
        p = subprocess.run([sys.executable, r"app\main.py", flag],
                           capture_output=True, cwd=r"C:\Users\lucha\SPAI\cpp-tutor", timeout=540)
        out.write("=== %s RC=%d\n" % (flag, p.returncode))
        out.write("STDOUT:\n%s\n" % p.stdout.decode("utf-8", "replace"))
        out.write("STDERR:\n%s\n" % p.stderr.decode("utf-8", "replace"))
    except subprocess.TimeoutExpired:
        out.write("=== %s TIMEOUT\n" % flag)
out.close()
print("diag written")