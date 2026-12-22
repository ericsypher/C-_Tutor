# -*- coding: utf-8 -*-
import io, sys
import pypdf

src = r"C:\Users\lucha\SPAI\GigaChat API_ как подключить, получить ключ и использовать в приложениях.pdf"
dst = r"C:\Users\lucha\SPAI\cpp-tutor\data_gigachat_pdf_extract.txt"

r = pypdf.PdfReader(src)
print("PAGES", len(r.pages))
parts = []
for i, pg in enumerate(r.pages):
    try:
        t = pg.extract_text() or ""
    except Exception as e:
        t = "ERR " + str(e)
    parts.append("=== PAGE %d ===\n%s" % (i + 1, t))
txt = "\n".join(parts)
io.open(dst, "w", encoding="utf-8").write(txt)
print("WROTE", dst, "bytes", len(txt.encode("utf-8")))