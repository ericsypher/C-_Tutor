# -*- coding: utf-8 -*-
"""Пруф «билд не закрывается принудительно / закрытый stdin: close-wait ~60 с».

Сценарий: stdin закрыт ДО первого input (имитация «вставил код, stdin закрылся»).
Ожидается: exe НЕ убивается харнессом на 240 с и не крутится бесконечно — он
сообщает «Ввод прерван», ждёт до 60 с (close_wait) и выходит 0 сам.
"""
import io, subprocess, sys, time

exe = r"C:\Users\lucha\SPAI\cpp-tutor\dist\cpp_tutor.exe"
t0 = time.time()
p = subprocess.run([exe], stdin=subprocess.DEVNULL, capture_output=True,
                   cwd=r"C:\Users\lucha\SPAI\cpp-tutor\dist", timeout=75)
elapsed = time.time() - t0
out = (p.stdout or b"").decode("utf-8", "replace")
err = (p.stderr or b"").decode("utf-8", "replace")
io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_close_wait_proof.txt", "w", encoding="utf-8").write(out)
res = io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_close_wait_proof_result.txt", "w", encoding="utf-8")
res.write("CLOSED_STDIN_RC=%d\n" % p.returncode)
res.write("ELAPSED_SEC=%.1f\n" % elapsed)
res.write("HAS_INTERRUPTED_MSG=%s\n" % ("ввод прерван" in out.lower()))
res.write("HAS_CLOSEWAIT_MSG=%s\n" % ("закроется через 60" in out.lower() or "закроется через" in out.lower()))
res.write("ERR_EMPTY=%s\n" % (err.strip() == ""))
res.write("TIMEOUT_240_HIT=%s\n" % (elapsed > 70))
res.close()
print("elapsed=%.1fs rc=%d" % (elapsed, p.returncode))