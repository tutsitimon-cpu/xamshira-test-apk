# -*- coding: utf-8 -*-
"""dmed_src.py dan www/data/dmed-savodxonlik.json (testlar) yasaydi."""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
import dmed_src as S
from translit import cyr_safe, norm_lat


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
                  "uz_cyr": {"q": cyr_safe(q), "opts": [cyr_safe(o) for o in opts]},
                  "uz_lat": {"q": norm_lat(q), "opts": [norm_lat(o) for o in opts]},
                  "ru": {"q": qr, "opts": optr},
                  "en": {"q": qe, "opts": opte}})
json.dump(tests, open(os.path.join(ROOT, "www", "data", "dmed-savodxonlik.json"), "w", encoding="utf-8"), ensure_ascii=False)

print("DMED/savodxonlik:", len(tests), "ta test")
