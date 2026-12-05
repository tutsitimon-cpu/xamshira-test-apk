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
    "Wi-Fi": "Vay-Fay", "WiFi": "Vay-Fay", "Wi-fi": "Vay-Fay",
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


# --- Tibbiy va umumiy belgilar, birliklar, qisqartmalar ---
_UZ_ACR = {  # o'zbekcha harf nomlari bilan o'qiladi
    "OIV": "O-I-Ve", "EKG": "E-Ka-Ge", "EEG": "E-E-Ge", "JSST": "Je-Es-Es-Te", "BSJ": "Be-Es-Je",
    "IFA": "I-Ef-A", "PZR": "Pe-Ze-Er", "KT": "Ka-Te", "MRT": "Em-Er-Te", "UTT": "U-Te-Te",
    "QVP": "Qu-Ve-Pe", "FGDS": "Ef-Ge-De-Es", "RNK": "Er-En-Ka", "DNK": "De-En-Ka", "AKDS": "A-Ka-De-Es",
    "ADS-M": "A-De-Es-Em", "OPV": "O-Pe-Ve", "TVI": "Te-Ve-I", "ART": "A-Er-Te", "IB": "I-Be",
    "JSHSHIR": "Je-Sha-Sha-I-Er", "AKT": "A-Ka-Te", "ERI": "E-Er-I", "ALT": "A-El-Te", "AST": "A-Es-Te", "ABO": "A-Be-O",
    "SMV": "Es-Em-Ve", "XUQ": "Xa-U-Qu", "TTG": "Te-Te-Ge", "PF": "Pe-Ef", "OʻRQ": "Oʻ-Er-Qu",
    "TB": "taʼsir birligi", "mV": "millivolt",
}
_UNIT = {  # raqamdan keyin keladigan birliklar
    "mm sim. ust.": "millimetr simob ustuni", "mm simob ustuni": "millimetr simob ustuni",
    "mmol/l": "millimol litr", "g/l": "gramm litr", "l/daq": "litr daqiqasiga", "ml/kg": "millilitr kilogrammiga",
    "mm/s": "millimetr sekundiga", "TB/ml": "taʼsir birligi millilitrda",
    "mkg": "mikrogramm", "mg": "milligramm", "kg": "kilogramm", "ml": "millilitr", "sm": "santimetr",
    "mm": "millimetr", "g": "gramm", "l": "litr", "°C": "gradus", "°": "gradus", "m²": "metr kvadrat",
}
_ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10, "XI": 11, "XII": 12}
_FRAC_DEN = {1: "oʻndan", 2: "yuzdan", 3: "mingdan"}


def _dec(m):
    a, b = m.group(1), m.group(2)
    if set(b) == {"0"}:
        return num_words(int(a))
    return f"{num_words(int(a))} butun {_FRAC_DEN.get(len(b), 'mingdan')} {num_words(int(b))}"


def med_norm(text):
    L = _LETTER
    # maxsus formulalar
    text = text.replace("vazn kg / boʻy m²", "vazn kilogrammda, boʻyning metrdagi kvadratiga boʻlinadi")
    text = text.replace("puls / sistolik bosim", "puls, sistolik bosimga boʻlinadi")
    text = re.sub(r"\s:\s", " boʻlinadi ", text)                       # hajm = doza : konsentratsiya
    text = re.sub(r"~\s*", "taxminan ", text)
    # "+2...+8 °C da" -> "plyus 2 dan plyus 8 gradusgacha boʻlgan haroratda"
    text = re.sub(r"\+(\d+)\s*\.\.\.\s*\+(\d+)\s*°C\s+da\b", r"plyus \1 dan plyus \2 gradusgacha boʻlgan haroratda", text)
    text = re.sub(r"\+(\d+)\s*\.\.\.\s*\+(\d+)\s*°C", r"plyus \1 dan plyus \2 gradus", text)
    text = re.sub(r"\+(\d+)\s*\.\.\.\s*\+(\d+)", r"plyus \1 dan plyus \2 gacha", text)
    text = text.replace('"+" belgisi', "plyus belgisi").replace("«+", "«plyus ")
    text = re.sub(r"№\s*(\d+)", r"raqam \1", text)
    text = text.replace("TB/ml", "taʼsir birligi millilitrda")
    # birliklar (raqam yoki qavsdan keyin)
    for k in sorted(_UNIT, key=len, reverse=True):
        text = re.sub(rf"(?<=[\d)\s])\s*{re.escape(k)}(?![{L}\d])", " " + _UNIT[k], text) if k.startswith("°") else \
               re.sub(rf"(?<=[\d)])\s*{re.escape(k)}(?![{L}\d])|(?<=\d )\s*{re.escape(k)}(?![{L}\d])|(?<=\()(?={re.escape(k)}\))", 
                      lambda m, v=_UNIT[k]: (" " + v) if m.group(0) else "", text)
    text = re.sub(r"\b(gradus|foiz|millilitr|milligramm|mikrogramm|kilogramm|gramm|litr|santimetr|millimetr|millimol litr|gramm litr)\s+(dan|da|ga|gacha|ni|ning|li|lik|gi)\b",
                  r"\1\2", text)
    text = re.sub(rf"\((ml|mg|kg|sm|mm)\)", lambda m: "(" + _UNIT[m.group(1)] + ")", text)
    text = re.sub(rf"(?<![{L}])(ml|mg|kg)(?= li\b)", lambda m: _UNIT[m.group(1)], text)
    # foiz
    text = re.sub(r"\s*%\s*li\b", " foizli", text)
    text = re.sub(r"\s*%\s?(dan|da|ga|gacha|ni|ning|lik|gi)\b", r" foiz\1", text)
    text = re.sub(r"\s*%", " foiz", text)
    # tenglik
    text = re.sub(r"\s*=\s*", " teng ", text)
    # kasrlar: 2/3 -> uchdan ikki; bosim 140/90 -> 140 ga 90; 058/u -> 058 u
    text = re.sub(r"(\d+)/[uU]\b", r"\1 u", text)
    def _slash(m):
        a, b = m.group(1), m.group(2)
        if a.isdigit() and b.isdigit() and int(a) < int(b) <= 10:
            return f"{num_words(int(b))}dan {num_words(int(a))}"
        return f"{a} ga {b}"
    text = re.sub(r"(\d+(?:–\d+)?)/(\d+(?:–\d+)?)", _slash, text)
    text = re.sub(r"(?<=\d)/daq\b", " daqiqasiga", text)
    # so'z/so'z -> "so'z yoki so'z"; ajratuvchi " / " -> pauza
    text = text.replace("va/yoki", "va yoki")
    text = re.sub(rf"(?<=[{L}\d])/(?=[{L}])", " yoki ", text)
    text = re.sub(r"\s+/\s+", ", ", text)
    # o'nli kasr: 36,5 -> o'ttiz olti butun o'ndan besh
    text = re.sub(r"(?<![\d,])(\d+),(\d{1,3})(?![\d])", _dec, text)
    # rim raqamlari: "II daraja" -> "ikkinchi daraja", "A(II)" -> "A ikkinchi"
    def _rom(m):
        r, suf = m.group(1), m.group(2) or ""
        return ordinal_words(_ROMAN[r]) + ((" " + suf) if suf else "")
    text = re.sub(rf"(?<![{L}\d-])(I|V|X)(?=\s*(?:,\s*II\b|daraja|bosqich|guruh|tur\b|—|\())", lambda m: ordinal_words(_ROMAN[m.group(1)]), text)
    text = re.sub(rf"(?<![{L}\d-])(II|III|IV|VI|VII|VIII|IX|XI|XII|(?<=\()I|(?<=\()V|(?<=\()X)(?:(?<=III)([AB]))?(?![{L}\d-])", _rom, text)
    text = re.sub(r"\(\s*(\w+inchi|\w+nchi)\s*\)", r" \1", text)            # A(ikkinchi) -> A ikkinchi
    # o'zbekcha qisqartmalar
    for k in sorted(_UZ_ACR, key=len, reverse=True):
        text = re.sub(rf"(?<![{L}\d]){re.escape(k)}(?:[ʼ'](?=[a-z])|(?=[a-z])|(?![{L}\d]))", lambda m, v=_UZ_ACR[k]: v, text)
    return text


def speak_norm(text):
    # uzunroq kalitlar birinchi (HTTPS -> HTTP dan oldin)
    for k in sorted(SPEAK_LEXICON, key=len, reverse=True):
        # "Wordʼda" -> "Vordda" (qo'shimchadan oldingi tutuq belgisi olib tashlanadi)
        text = re.sub(rf"(?<![{_LETTER}\d.]){re.escape(k)}(?:[ʼ'](?=[a-z])|(?![{_LETTER}\d]))",
                      lambda m, v=SPEAK_LEXICON[k]: v, text)
    text = re.sub(r"(?<=\s)\+(?=\s)", "plyus", text)          # Ctrl + N
    # tugma harflari inglizcha nomi bilan: "Kontrol plyus N" -> "Kontrol plyus En"
    text = re.sub(r"(?<=plyus )([A-Z])(?![A-Za-z\d])", lambda m: _EN_LETTER[m.group(1)], text)
    text = re.sub(r"\s*[→↔]\s*", ", ", text)                  # Fayl → Yaratish: qisqa pauza
    text = re.sub(r"^\s*@\s*$", "kuchukcha, yaʼni at belgisi", text)
    text = re.sub(r"^\s*=\s*$", "teng belgisi", text)
    text = med_norm(text)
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
