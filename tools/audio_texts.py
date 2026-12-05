# -*- coding: utf-8 -*-
"""Ilovadagi savol-javoblardan ovozga aylantiriladigan matnlar ro'yxatini tuzadi.

Har bir element: {"name": "<fayl nomi>.mp3", "ssml": "<SSML>", "chars": N}
Fayl nomlari ilova ichida ham xuddi shu qoida bilan hosil qilinadi:
  oral-<toifa kaliti>-<id>.mp3      (masalan oral-oliy-toifa-12.mp3)
  test-<mutaxassislik>-<id>.mp3     (masalan test-hamshiralik-ishi-5.mp3)
"""
import json, re, sys, hashlib
from xml.sax.saxutils import escape

VOICE = "uz-UZ-MadinaNeural"
# Og'zaki savollar www/data/oral-*.json fayllarida (ilova ularni kerak bo'lganda yuklaydi)
ORAL_FILES = [("oliy-toifa", "oral-oliy"), ("1-toifa", "oral-birinchi"), ("2-toifa", "oral-ikkinchi"),
              # patronaj: faqat yangi (boshqa bankdan olinmagan) savollar; nom "audio" maydonidan olinadi
              ("oliy-toifa", "oral-pat-oliy"), ("1-toifa", "oral-pat-birinchi"), ("2-toifa", "oral-pat-ikkinchi"),
              # AKT xodimlari (nom "audio" maydonidan: oral-akt-6NNN.mp3)
              ("akt", "oral-akt")]
TEST_SPECIALTIES = ["hamshiralik-ishi", "hamshiralik-patronaj", "akt-xodimi", "dmed-savodxonlik"]


def clean_lines(text):
    """Matnni gaplar ro'yxatiga ajratadi: ro'yxat belgilarini olib tashlaydi."""
    out = []
    for line in text.replace("\r", "").split("\n"):
        line = re.sub(r"^\s*[-•*–—]\s*", "", line).strip()
        if line:
            out.append(line)
    return out


# --- Talaffuzni to'g'rilash (faqat ovoz uchun; ekrandagi matn o'zgarmaydi) ---
# Qisqartmalar: TTS ularni noto'g'ri o'qiydi (masalan DMED -> "Demed")
SPEAK_LEXICON = {
    "DMED": "Dimed", "dmed": "dimed",
    # fayl kengaytmalari
    ".docx": "nuqta dok-iks", ".xlsx": "nuqta iks-el-es-iks", ".pptx": "nuqta pi-pi-ti-iks",
    # dasturlar va xizmatlar
    "PowerPointʼda": "Pauerpointda", "PowerPoint": "Pauerpoint", "Microsoft": "Maykrosoft",
    "Word": "Vord", "Excel": "Eksel", "Windows": "Vindous", "Google": "Gugl", "Chrome": "Xrom",
    "Drive": "Drayv", "YouTube": "Yutub", "Ethernet": "Ezernet", "Firewall": "Fayrvol",
    "Ransomware": "Rensomver", "Big Data": "Big Deyta", "Shut down": "Shat daun",
    "Bold": "Bould", "Italic": "Italik", "Underline": "Anderlayn", "AVERAGE": "Everij", "SUM": "Sam",
    "Ctrl": "Kontrol", "Win": "Vin", "MyID": "May Ay-Di", "MyGov": "May Gov",
    "IaaS": "Ays", "PaaS": "Pas", "SaaS": "Sas",
    # inglizcha qisqartmalar (IT sohasida shunday o'qiladi)
    "HTTPS": "Eych-Ti-Ti-Pi-Es", "HTTP": "Eych-Ti-Ti-Pi", "DHCP": "Di-Eych-Si-Pi", "DNS": "Di-En-Es",
    "IPv4": "Ay-Pi versiya toʻrt", "IPv6": "Ay-Pi versiya olti", "IP": "Ay-Pi", "URL": "Yu-Ar-El",
    "VPN": "Vi-Pi-En", "LAN": "Lan", "WAN": "Van", "SSD": "Es-Es-Di", "SSH": "Es-Es-Eych",
    "TCP": "Ti-Si-Pi", "UDP": "Yu-Di-Pi", "MAC": "Mak", "RAID": "Reyd", "RDP": "Ar-Di-Pi",
    "UPS": "Yu-Pi-Es", "UTP": "Yu-Ti-Pi", "LTE": "El-Ti-I", "4G": "Fo Ji", "5G": "Fayv Ji",
    "2FA": "Tu-Ef-Ey", "OSI": "O-Es-Ay", "CIA": "Si-Ay-Ey", "FTTH": "Ef-Ti-Ti-Eych", "FTTx": "Ef-Ti-Ti-Iks",
    "xDSL": "Iks-Di-Es-El", "NAS": "Nas", "IEEE": "Ay-Tripl-I", "SMS": "Es-Em-Es", "IT": "Ay-Ti", "ID": "Ay-Di",
    "F5": "Ef besh", "B3": "Bi uch",
    "Cat5e": "Ket besh-i", "Cat6": "Ket olti",
    # domenlar
    "my.gov.uz": "may nuqta gov nuqta uz", "data.egov.uz": "deyta nuqta igov nuqta uz",
    "docs.dmed.uz": "doks nuqta dimed nuqta uz", "edo.ijro.uz": "edo nuqta ijro nuqta uz", "lex.uz": "leks nuqta uz",
}

_EN_LETTER = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ",
    ["Ey", "Bi", "Si", "Di", "I", "Ef", "Ji", "Eych", "Ay", "Jey", "Key", "El", "Em", "En", "O", "Pi",
     "Kyu", "Ar", "Es", "Ti", "Yu", "Vi", "Dabl-yu", "Iks", "Vay", "Zed"]))

_UNITS = ["", "bir", "ikki", "uch", "toʻrt", "besh", "olti", "yetti", "sakkiz", "toʻqqiz"]
_TENS = ["", "oʻn", "yigirma", "oʻttiz", "qirq", "ellik", "oltmish", "yetmish", "sakson", "toʻqson"]


def num_words(n):
    """Butun sonni o'zbekcha so'z bilan (sanoq son): 2026 -> 'ikki ming yigirma olti'."""
    if n == 0:
        return "nol"
    w = []
    if n >= 1000:
        w.append(num_words(n // 1000) + " ming"); n %= 1000
    if n >= 100:
        w.append(_UNITS[n // 100] + " yuz"); n %= 100
    if n >= 10:
        w.append(_TENS[n // 10]); n %= 10
    if n:
        w.append(_UNITS[n])
    return " ".join(w)


def ordinal_words(n):
    """Tartib son: 2026 -> 'ikki ming yigirma oltinchi', 1 -> 'birinchi'."""
    w = num_words(n)
    return w + ("nchi" if w[-1] in "aeiou" else "inchi")


_LETTER = "A-Za-zʻʼ'"


def speak_norm(text):
    # uzunroq kalitlar birinchi (HTTPS -> HTTP dan oldin)
    for k in sorted(SPEAK_LEXICON, key=len, reverse=True):
        # "Wordʼda" -> "Vordda" (qo'shimchadan oldingi tutuq belgisi olib tashlanadi)
        text = re.sub(rf"(?<![{_LETTER}\d.]){re.escape(k)}(?:[ʼ'](?=[a-z])|(?![{_LETTER}\d]))",
                      lambda m, v=SPEAK_LEXICON[k]: v, text)
    text = re.sub(r"(?<=\s)\+(?=\s)", "plyus", text)          # Ctrl + N
    # tugma harflari inglizcha nomi bilan: "Kontrol plyus N" -> "Kontrol plyus En"
    text = re.sub(r"(?<=plyus )([A-Z])(?![A-Za-z\d])", lambda m: _EN_LETTER[m.group(1)], text)
    text = re.sub(r"\s*→\s*", ", keyin ", text)                # Fayl → Yaratish
    text = re.sub(r"^\s*@\s*$", "kuchukcha, yaʼni at belgisi", text)
    # "2022-yil", "1-stol", "3-kunida" -> tartib son ("ikki ming yigirma ikkinchi yil")
    # "2-3-kunida" -> "ikki-uchinchi kunida"
    text = re.sub(rf"(?<![\d{_LETTER}])(\d{{1,4}})-(\d{{1,4}})-(?=[{_LETTER}])",
                  lambda m: num_words(int(m.group(1))) + "-" + ordinal_words(int(m.group(2))) + " ", text)
    # "PF-6079-son" -> "PF olti ming yetmish toʻqqizinchi son"
    text = re.sub(rf"(?<=[{_LETTER}])-(\d{{1,6}})-(?=[{_LETTER}])",
                  lambda m: " " + ordinal_words(int(m.group(1))) + " ", text)
    text = re.sub(rf"(?<![\d{_LETTER}-])(\d{{1,6}})-(?=[{_LETTER}])",
                  lambda m: ordinal_words(int(m.group(1))) + " ", text)
    # "1- va 5-daqiqalarda" -> "birinchi va beshinchi daqiqalarda"
    text = re.sub(rf"(?<![\d{_LETTER}-])(\d{{1,6}})-(?=\s*(?:,|va\b|yoki\b))",
                  lambda m: ordinal_words(int(m.group(1))), text)
    # "2026 yil", "2026 yilda" (chiziqchasiz) -> ham tartib son
    text = re.sub(r"(?<![\d-])(1[89]\d\d|20\d\d)(?=\s+yil)", lambda m: ordinal_words(int(m.group(1))), text)
    return text


def para(lines, pause_ms=450):
    parts = []
    for ln in lines:
        parts.append(escape(speak_norm(ln)))
        parts.append(f'<break time="{pause_ms}ms"/>')
    return "".join(parts)


def ssml(body):
    return ("<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' xml:lang='uz-UZ'>"
            f"<voice name='{VOICE}'><prosody rate='-6%'>{body}</prosody></voice></speak>")


def build(index_html, data_dir):
    items = []
    for key, fname in ORAL_FILES:
        for x in json.load(open(f"{data_dir}/{fname}.json", encoding="utf-8")):
            if x.get("src"):
                continue  # ovozi asl bankdagi fayldan olinadi
            q, a = x["uz_lat"]["q"], x["uz_lat"]["a"]
            body = (f"Savol. <break time='300ms'/>{para(clean_lines(q), 400)}"
                    f"<break time='900ms'/>Javob. <break time='300ms'/>{para(clean_lines(a))}")
            items.append({"name": x.get("audio") or f"oral-{key}-{x['id']}.mp3", "ssml": ssml(body), "chars": len(q) + len(a)})
    for sp in TEST_SPECIALTIES:
        data = json.load(open(f"{data_dir}/{sp}.json", encoding="utf-8"))
        for x in data:
            q = x["uz_lat"]["q"]; ans = x["uz_lat"]["opts"][x["correct_index"]]
            body = (f"Savol. <break time='300ms'/>{para(clean_lines(q), 400)}"
                    f"<break time='900ms'/>Toʻgʻri javob: <break time='300ms'/>{escape(speak_norm(ans))}")
            items.append({"name": f"test-{sp}-{x['id']}.mp3", "ssml": ssml(body), "chars": len(q) + len(ans)})
    for it in items:
        it["hash"] = hashlib.sha1(it["ssml"].encode("utf-8")).hexdigest()[:12]
    return items


if __name__ == "__main__":
    items = build(sys.argv[1], sys.argv[2])
    print(len(items), "ta fayl,", sum(i["chars"] for i in items), "belgi")


# GitHub bitta release'da ko'pi bilan 1000 ta fayl saqlaydi, shuning uchun fayllar ikki release'ga bo'linadi.
# Ilova ichidagi audioUrl() ham xuddi shu qoidadan foydalanadi.
def release_for(name):
    if "hamshiralik-patronaj" in name or "akt-" in name or "dmed-" in name or re.match(r"^oral-.+-5\d{3}\.mp3$", name):
        return "audio-v2"
    return "audio-v1"
