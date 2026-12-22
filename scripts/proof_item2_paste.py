# -*- coding: utf-8 -*-
import io, subprocess

exe = r"C:\Users\lucha\SPAI\cpp-tutor\dist\cpp_tutor.exe"
inp = "8\n03\n2\n1\nint main(){return 0;}\n\n0\n"
p = subprocess.run([exe], input=inp, capture_output=True, text=True,
                   encoding="utf-8", errors="backslashreplace",
                   cwd=r"C:\Users\lucha\SPAI\cpp-tutor\dist", timeout=70)
out = p.stdout or ""
err = p.stderr or ""
f = io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_item2_paste_out.txt", "w", encoding="utf-8")
f.write(out)
f.close()
r = io.open(r"C:\Users\lucha\SPAI\cpp-tutor\dist\exe_item2_paste_result.txt", "w", encoding="utf-8")
r.write("ITEM2_PASTE_RC=%d\n" % p.returncode)
r.write("PASTE_SAVED=%s\n" % ("Код сохранён" in out))
r.write("MENU_SHOWN=%s\n" % ("Выберите пункт меню" in out))
r.write("GOODBYE=%s\n" % ("До свидания" in out))
r.write("ERR_EMPTY=%s\n" % (err.strip() == ""))
r.write("LINES=%d\n" % len(out.splitlines()))
r.write("SEPS=%d\n" % sum(1 for l in out.splitlines() if len(l) >= 60 and set(l) == {"="}))
r.close()
print("rc=%d paste_saved=%s goodbye=%s err_empty=%s lines=%d" % (p.returncode, "Код сохранён" in out, "До свидания" in out, err.strip() == "", len(out.splitlines())))