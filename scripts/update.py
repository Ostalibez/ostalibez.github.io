"""Ostali bez: skuplja javne najave prekida i pravi data.json.

Pokreće ga GitHub Actions svakih 30 minuta. Koristi samo standardnu Python biblioteku.
Ako neki izvor ne uspije, zadrži stare podatke za taj izvor i zabilježi grešku u "greske".
"""
import html
import json
import re
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.json"
ARCHIVE = ROOT / "arhiva"
TZ = ZoneInfo("Europe/Sarajevo")
NOW = datetime.now(TZ)
TODAY = NOW.date()

VIK_URL = "https://www.viksa.ba/objave/servisne_informacije"
EP_URL = "https://www.epbih.ba/stranica/servisne-informacije"
TOP_URL = "https://www.toplanesarajevo.ba/"
TOP_LINK = "https://www.toplanesarajevo.ba/korisnici/obavijest-o-radovima"
GAS_URL = "https://www.sarajevogas.ba/category/vijesti/servisna-informacija/"

# Općine Kantona Sarajevo (kako ih piše Elektroprivreda)
KS = {"Centar", "Stari Grad", "Novo Sarajevo", "Novi Grad", "Ilidža", "Vogošća", "Hadžići", "Ilijaš", "Trnovo"}


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (OstaliBez; +https://ostalibez.github.io/)"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read().decode("utf-8", errors="replace")


def text(fragment):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


def parse_date(s):
    m = re.search(r"(\d{1,2})\.\s?(\d{1,2})\.\s?(\d{4})", s)
    return datetime(int(m[3]), int(m[2]), int(m[1])).date() if m else None


SKRACENICE = re.compile(r"\b(Dr|Prof|Mr|Sv|Ing|br|ef)\.\s*")


def ulice_iz(recenica):
    """Iz rečenice "... u ulici X", "... u ulicama: X, Y i Z" ili "... za naselja: X, Y" vrati spisak."""
    recenica = re.sub(r",?\s+te\s+u\s+naseljima\s*", ", ", recenica)
    # spisak počinje iza "vodosnabdijevanja", da "radovi u ulici X, zbog čega..." ne uđe u spisak
    i = recenica.lower().rfind("vodosnabd")
    m = re.search(r"\b(?:ulic(?:ama|i)|naselj(?:ima|a|u))\s*:?\s*(.+)$", recenica[max(i, 0):])
    if not m:
        return []
    out = []
    for u in re.split(r",|\s+i\s+", m[1].strip(" .")):
        u = u.strip(" .").replace("\u00a7", ".")
        if re.match(r"dio naselja\s+", u, re.I):
            u = re.sub(r"dio naselja\s+", "", u, flags=re.I) + " (dio)"
        if u and len(u) < 60:
            out.append(u)
    return out


def voda():
    page = get(VIK_URL)
    out = []
    for block in re.finditer(r'<a href="(/clanak/\d+)">\s*<div class="d-flex service-item-top(.*?)</a>', page, re.S):
        link, body = block[1], block[2]
        ps = re.findall(r"<p[^>]*>(.*?)</p>", body, re.S)
        title = text((re.search(r"<h5[^>]*>(.*?)</h5>", body, re.S) or [None, ""])[1])
        if len(ps) < 2:
            continue
        objava, sadrzaj = text(ps[0]), text(ps[1])
        low = (title + " " + sadrzaj).lower()
        if "kanalizac" in low or "vodosnabd" not in low and "vodovod" not in low:
            continue
        zadani = parse_date(title) or parse_date(objava)
        sadrzaj = re.sub(r"\.?\s+Normalizaciju", ". Normalizaciju", sadrzaj)
        sadrzaj = re.sub(r"\s+Za sve informacije.*$", "", sadrzaj)
        povratak = re.search(r"(Normalizaciju[^.]*\.)", sadrzaj)
        # "Dr. Mustafe" i "ef. Musića" ne smiju prekinuti rečenicu; § se poslije vraća u tačku
        zasticeno = SKRACENICE.sub(lambda m: m[1] + "\u00a7 ", sadrzaj)
        po_danu, zadnji = {}, None
        for rec in re.split(r"\.\s+(?=[A-ZČĆŠŽĐ])", zasticeno):
            # datum iz rečenice važi i za sljedeće rečenice bez datuma
            zadnji = parse_date(rec) or zadnji
            if "vodosnabd" not in rec.lower() or rec.startswith("Normalizaciju"):
                continue
            ulice = ulice_iz(rec)
            dan = zadnji or zadani
            if not ulice or not dan:
                continue
            lista = po_danu.setdefault(dan, [])
            lista += [u for u in ulice if u not in lista]
        for dan, ulice in po_danu.items():
            if dan < TODAY:
                continue
            out.append({
                "datum": dan.isoformat(),
                "objava": objava.replace(" u ", " "),
                "naslov": title,
                "napomena": povratak[1] if povratak else "",
                "ulice": ulice,
                "izvor": "https://www.viksa.ba" + link,
            })
    out.sort(key=lambda x: (x["datum"], x["objava"]))
    return out


def struja():
    page = get(EP_URL)
    rows = []
    for ed, row in re.findall(r'<tr class="item" data-ed="(\w+)"[^>]*>(.*?)</tr>', page, re.S):
        tds = [text(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if tds and tds[0] == "Hadžici":  # Elektroprivreda piše bez kvačice
            tds[0] = "Hadžići"
        if len(tds) < 5 or tds[0] not in KS:
            continue
        dan = parse_date(tds[3])
        if not dan or dan < TODAY:
            continue
        vrijeme = tds[4].replace("-", "–")
        rows.append([tds[0], tds[1], tds[2], dan.isoformat(), vrijeme])
    if not rows and "data-ed=" not in page:
        raise RuntimeError("tabela Elektroprivrede nije pronađena (možda je stranica promijenjena)")
    # ukloni duplikate, sortiraj po datumu, vremenu, općini, ulici
    seen, out = set(), []
    for r in sorted(rows, key=lambda r: (r[3], r[4], r[0], r[1])):
        k = tuple(r)
        if k not in seen:
            seen.add(k)
            out.append(r)
    return out


def stanova(broj):
    """"81" -> "81 stan", "3 PP" -> "3 posl. prostora"."""
    m = re.match(r"\s*(\d+)\s*(PP)?", broj or "")
    if not m:
        return broj.strip()
    n = int(m[1])
    if m[2]:
        return f"{n} posl. {'prostor' if n % 10 == 1 and n % 100 != 11 else 'prostora'}"
    if n % 10 == 1 and n % 100 != 11:
        return f"{n} stan"
    return f"{n} {'stana' if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14 else 'stanova'}"


def grijanje():
    """Čita tabelu "Pregled objekata koji se ne griju" sa stranice Toplana."""
    page = get(TOP_LINK)
    if "<table" not in page:
        raise RuntimeError("tabela Toplana nije pronađena (možda je stranica promijenjena)")
    tbody = (re.search(r"<tbody>(.*?)</tbody>", page, re.S) or [None, ""])[1]
    objekti = []
    for row in re.findall(r"<tr>(.*?)</tr>", tbody, re.S):
        td = [text(t) for t in re.findall(r"<td[^>]*>(.*?)</td>", row, re.S)]
        if len(td) < 8:
            continue
        rok = re.search(r"(\d{1,2}\.\d{1,2}\.\d{4})\.?\s*(\d{1,2}:\d{2})?", td[5])
        objekti.append({
            "kotlovnica": td[0], "adresa": td[1], "nadleznost": td[2],
            "od": td[4], "do": td[5] if rok else "", "stanova": stanova(td[6]), "razlog": td[7],
        })
    if not objekti:
        return {"ok": True, "tekst": "Toplane nemaju objekata koji se ne griju.", "kratko": "uredno",
                "objekti": [], "izvor": TOP_LINK}

    def kad(o):
        m = re.search(r"(\d{1,2})\.(\d{1,2})\.\d{4}\.?\s*(\d{1,2}:\d{2})?", o["do"])
        if not m:
            return ""
        dan = f"{int(m[1])}.{int(m[2])}."
        isti = TODAY.day == int(m[1]) and TODAY.month == int(m[2])
        return f", do {m[3]}" if isti and m[3] else f", do {dan}" + (f" {m[3]}" if m[3] else "")

    def broj(o):
        m = re.match(r"\d+", o["stanova"])
        return (0 if "posl" in o["stanova"] else 1, int(m[0]) if m else 0)

    objekti.sort(key=broj, reverse=True)
    dijelovi = [f"{o['kotlovnica']} ({o['stanova'].replace('posl. prostora', 'PP').replace('posl. prostor', 'PP')}{kad(o)})"
                for o in objekti]
    tekst = "Ne grije se: " + "; ".join(f"{o['kotlovnica']}, {o['adresa']} ({o['stanova']}{kad(o)}): {o['razlog'].rstrip('.')}" for o in objekti) + "."
    kratko = "ne grije " + (", ".join(dijelovi) if len(objekti) <= 2
                            else f"{len(objekti)} kotlovnica, npr. {dijelovi[0]}")
    return {"ok": False, "tekst": tekst, "kratko": kratko, "objekti": objekti, "izvor": TOP_LINK}


def plin():
    page = get(GAS_URL)
    granica = TODAY - timedelta(days=3)
    mjeseci = {"januara": 1, "februara": 2, "marta": 3, "aprila": 4, "maja": 5, "juna": 6, "jula": 7, "augusta": 8,
               "septembra": 9, "oktobra": 10, "novembra": 11, "decembra": 12}
    for art in re.findall(r"<article.*?</article>", page, re.S):
        t = text(art)
        m = re.search(r"(\d{1,2})\.\s*([A-Za-zčćšžđ]+)\s+(\d{4})", t)
        if not m or m[2].lower() not in mjeseci:
            continue
        dan = datetime(int(m[3]), mjeseci[m[2].lower()], int(m[1])).date()
        if dan < granica:
            continue
        if re.search(r"prekid|obustav|bez plina|smanjen\w* pritis", t, re.I):
            return {"ok": False, "tekst": "Sarajevogas ima najavu o prekidu ili smanjenom pritisku. Provjeri detalje.", "izvor": GAS_URL}
    return {"ok": True, "tekst": "Sarajevogas nema objavljenih najava prekida.", "izvor": GAS_URL}


def main():
    old = json.loads(DATA.read_text("utf-8")) if DATA.exists() else {}
    data = {
        "azurirano": NOW.strftime("%Y-%m-%d %H:%M"),
        "status": dict(old.get("status", {})),
        "voda": old.get("voda", []),
        "struja": old.get("struja", []),
        "struja_izvor": EP_URL,
        "sponzor": old.get("sponzor"),
        "greske": [],
    }
    for name, fn in (("voda", voda), ("struja", struja)):
        try:
            data[name] = fn()
        except Exception as e:  # zadrži stare podatke za taj izvor
            data["greske"].append(f"{name}: {e}")
    for name, fn in (("grijanje", grijanje), ("plin", plin)):
        try:
            data["status"][name] = fn()
        except Exception as e:
            data["greske"].append(f"{name}: {e}")
    # stare najave izbaci i kad izvor ne radi
    data["voda"] = [v for v in data["voda"] if v.get("datum", "9999") >= TODAY.isoformat()]
    data["struja"] = [r for r in data["struja"] if r[3] >= TODAY.isoformat()]

    def same(a, b):
        return {k: v for k, v in a.items() if k != "azurirano"} == {k: v for k, v in b.items() if k != "azurirano"}

    try:
        staro = datetime.strptime(old.get("azurirano", ""), "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
    except ValueError:
        staro = None
    if old and same(old, data) and staro and NOW - staro < timedelta(hours=2):
        print("Nema promjena.")
        return
    DATA.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    ARCHIVE.mkdir(exist_ok=True)
    (ARCHIVE / f"{TODAY.isoformat()}.json").write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", "utf-8")
    print(f"Voda: {len(data['voda'])} najava, struja: {len(data['struja'])} redova, greške: {data['greske']}")
    if len(data["greske"]) == 4:
        sys.exit("Nijedan izvor nije uspio.")


if __name__ == "__main__":
    main()
