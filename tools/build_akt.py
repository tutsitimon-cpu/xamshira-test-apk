# -*- coding: utf-8 -*-
"""akt_src.py dan: www/data/akt-xodimi.json (testlar) va index.html ichidagi oral-data-akt blokini yasaydi."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import akt_src as S
from translit import cyr_safe as cyr, norm_lat

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

tests = []
for i, (q, opts, ci, qr, optr, qe, opte) in enumerate(S.TESTS, 1):
    assert len(opts) == len(optr) == len(opte) == 4 and 0 <= ci < 4, q
    # to'g'ri javob o'rni bir xil bo'lib qolmasligi uchun: to'g'ri variantni (i-1)%4 o'ringa almashtiramiz
    t = (i - 1) % 4
    if t != ci:
        opts, optr, opte = list(opts), list(optr), list(opte)
        for arr in (opts, optr, opte):
            arr[ci], arr[t] = arr[t], arr[ci]
        ci = t
    tests.append({"id": i, "correct_index": ci,
                  "uz_cyr": {"q": cyr(q), "opts": [cyr(o) for o in opts]},
                  "uz_lat": {"q": norm_lat(q), "opts": [norm_lat(o) for o in opts]},
                  "ru": {"q": qr, "opts": optr},
                  "en": {"q": qe, "opts": opte}})
json.dump(tests, open(os.path.join(ROOT, "www", "data", "akt-xodimi.json"), "w", encoding="utf-8"), ensure_ascii=False)

oral = []
for n, (q, a) in enumerate(S.ORAL, 1):
    oid = 6000 + n
    oral.append({"id": oid, "num": n, "uz_lat": {"q": norm_lat(q), "a": norm_lat(a)},
                 "uz_cyr": {"q": cyr(q), "a": cyr(a)}, "audio": f"oral-akt-{oid}.mp3"})
blob = json.dumps(oral, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
p = os.path.join(ROOT, "www", "index.html")
s = open(p, encoding="utf-8").read()
tag = '<script id="oral-data-akt" type="application/json">'
if tag in s:
    s = re.sub(re.escape(tag) + r".*?</script>", lambda m: tag + blob + "</script>", s, count=1, flags=re.S)
else:
    anchor = re.search(r'<script id="oral-data-pat-ikkinchi" type="application/json">.*?</script>', s, re.S)
    s = s[:anchor.end()] + "\n" + tag + blob + "</script>" + s[anchor.end():]
open(p, "w", encoding="utf-8").write(s)
print("AKT:", len(tests), "ta test,", len(oral), "ta og'zaki savol")
