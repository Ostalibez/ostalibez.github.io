"""Ostali bez: pravi dnevnu sliku s najavama i objavljuje je na Facebook stranicu i Instagram (Meta Graph API).

Pokreće ga GitHub Actions (.github/workflows/instagram.yml). Treba Pillow (pip install pillow).
Ključ Facebook stranice čita iz tajne META_TOKEN (GitHub → Settings → Secrets and variables → Actions).
Instagram nalog mora biti povezan s Facebook stranicom.

  python scripts/instagram.py --slika      napravi ig/DATUM.jpg i ispiše opis objave (ništa ne šalje)
  python scripts/instagram.py --provjeri   provjeri ključ: koja stranica i koji Instagram nalog
  python scripts/instagram.py --objavi     objavi sliku na Facebook i Instagram (jednom dnevno za svaku mrežu)
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from viber import poruka, kratko  # isti tekst kao na Viberu  # noqa: E402

DATA = ROOT / "data.json"
ZADNJE = ROOT / "instagram_zadnje.txt"
IG_DIR = ROOT / "ig"
FONTS = ROOT / "fonts"
TZ = ZoneInfo("Europe/Sarajevo")
SITE = "https://ostalibez.github.io"
API = "https://graph.facebook.com/v27.0/"
DANI = ["Ponedjeljak", "Utorak", "Srijeda", "Četvrtak", "Petak", "Subota", "Nedjelja"]
MJESECI = ["januar", "februar", "mart", "april", "maj", "juni", "juli", "august", "septembar", "oktobar", "novembar", "decembar"]
HASHTAGOVI = "#Sarajevo #KantonSarajevo #bezvode #bezstruje #ViK #Elektroprivreda #OstaliBez"

NAVY, NAVY2, LINE = (10, 18, 38), (17, 28, 56), (34, 48, 90)
SIG, WATER, WHITE, SOFT = (255, 212, 0), (61, 155, 255), (255, 255, 255), (154, 166, 196)


def dan_za(sada):
    return sada.date() if sada.hour < 12 else sada.date() + timedelta(days=1)


def font(ime, vel, tezina):
    from PIL import ImageFont
    f = ImageFont.truetype(str(FONTS / ime), vel)
    ose = f.get_variation_axes()
    f.set_variation_by_axes([tezina if o["name"] == b"Weight" else min(max(vel // 2, o["minimum"]), o["maximum"]) for o in ose])
    return f


def prelomi(draw, tekst, f, sirina):
    redovi, red = [], ""
    for rijec in tekst.split(" "):
        probni = (red + " " + rijec).strip()
        if draw.textlength(probni, font=f) <= sirina:
            red = probni
        else:
            redovi.append(red)
            red = rijec
    if red:
        redovi.append(red)
    return redovi


def slika(d, sada, putanja):
    from PIL import Image, ImageDraw
    W, H, M = 1080, 1350, 72
    img = Image.new("RGB", (W, H), NAVY)
    dr = ImageDraw.Draw(img)
    dan = dan_za(sada)
    iso = dan.isoformat()

    # zaglavlje
    dr.rounded_rectangle((M, 64, M + 56, 120), 14, fill=SIG)
    dr.polygon([(M + 31, 76), (M + 17, 96), (M + 27, 96), (M + 24, 110), (M + 39, 89), (M + 29, 89)], fill=NAVY)
    dr.text((M + 76, 92), "Ostali bez", font=font("InterTight.ttf", 40, 800), fill=WHITE, anchor="lm")
    dr.text((W - M, 92), "danas" if sada.hour < 12 else "sutra", font=font("Inter.ttf", 30, 600), fill=SIG, anchor="rm")
    dr.text((M, 170), f"{DANI[dan.weekday()]},", font=font("InterTight.ttf", 72, 800), fill=WHITE)
    dr.text((M, 250), f"{dan.day}. {MJESECI[dan.month - 1]}", font=font("InterTight.ttf", 72, 800), fill=SIG)

    y = 370
    naslov = font("InterTight.ttf", 40, 800)
    tekst_f = font("Inter.ttf", 30, 500)
    mali = font("Inter.ttf", 26, 500)

    def blok(boja, naziv, desno, redovi, max_redova):
        nonlocal y
        dr.rounded_rectangle((M, y, W - M, y + 8), 4, fill=boja)
        y += 30
        dr.text((M, y), naziv, font=naslov, fill=WHITE)
        dr.text((W - M, y + 6), desno, font=mali, fill=SOFT, anchor="ra")
        y += 62
        prikazani = 0
        for r in redovi:
            linije = prelomi(dr, r, tekst_f, W - 2 * M)
            if prikazani + len(linije) > max_redova:
                break
            for ln in linije:
                dr.text((M, y), ln, font=tekst_f, fill=(223, 229, 245))
                y += 42
                prikazani += 1
        y += 28

    # grijanje i plin: koliko redova trebaju, da se voda i struja skrate za toliko
    s = d.get("status", {})
    g_ok, p_ok = s.get("grijanje", {}).get("ok", True), s.get("plin", {}).get("ok", True)
    p_txt = "uredno" if p_ok else "ima najava, provjeri stranicu"
    g_txt = s.get("grijanje", {}).get("kratko") or ("uredno" if g_ok else "ima najava, provjeri stranicu")
    if g_ok:
        grij_redovi = [f"Grijanje: uredno  ·  Plin: {p_txt}"]
    else:
        grij_redovi = [f"Grijanje: {g_txt}", f"Plin: {p_txt}"]
    grij_n = min(3, sum(len(prelomi(dr, r, tekst_f, W - 2 * M)) for r in grij_redovi))
    vise = grij_n - 1
    V_MAX = 5 - min(vise, 1)
    S_MAX = 5 - max(0, vise - 1)

    # voda
    ulice_v = []
    for v in d.get("voda", []):
        if v.get("datum") == iso:
            ulice_v += [u for u in v.get("ulice", []) if u not in ulice_v]
    if ulice_v:
        tekst = " · ".join(ulice_v)
        linije = prelomi(dr, tekst, tekst_f, W - 2 * M)
        if len(linije) > V_MAX:
            # skrati na V_MAX redova i dodaj koliko ih je još
            vidljive, n = [], 0
            for u in ulice_v:
                if len(prelomi(dr, " · ".join(vidljive + [u]) + f" · i još {len(ulice_v)} ulica", tekst_f, W - 2 * M)) > V_MAX:
                    break
                vidljive.append(u)
            tekst = " · ".join(vidljive) + f" · i još {len(ulice_v) - len(vidljive)}"
        blok(WATER, "Voda", f"{len(ulice_v)} ulica · ViK", [tekst], V_MAX)
    else:
        blok(WATER, "Voda", "ViK", ["Nema najavljenih prekida."], 1)

    # struja: po općinama, broj ulica i vrijeme
    opc = {}
    for o, ulica, _b, datum, vrijeme in d.get("struja", []):
        if datum == iso:
            x = opc.setdefault(o, {"ulice": set(), "od": "99", "do": "00"})
            x["ulice"].add(ulica)
            a, b = vrijeme.split("–")
            x["od"], x["do"] = min(x["od"], a), max(x["do"], b)
    if opc:
        uk = sum(len(x["ulice"]) for x in opc.values())
        redovi = [f"{o}: {len(x['ulice'])} ulica, {kratko(x['od'] + '–' + x['do'])} h" for o, x in sorted(opc.items(), key=lambda t: -len(t[1]["ulice"]))]
        blok(SIG, "Struja", f"{uk} ulica · EP BiH", redovi, S_MAX)
    else:
        blok(SIG, "Struja", "EP BiH", ["Nema najavljenih prekida."], 1)

    blok((255, 138, 92), "Grijanje i plin", "Toplane · Sarajevogas", grij_redovi, 3)

    # podnožje
    dr.rounded_rectangle((M, H - 150, W - M, H - 64), 18, fill=SIG)
    dr.text((W // 2, H - 107), "Provjeri svoju ulicu: ostalibez.github.io", font=font("InterTight.ttf", 36, 800), fill=NAVY, anchor="mm")

    putanja.parent.mkdir(exist_ok=True)
    img.save(putanja, "JPEG", quality=90)


def opis(d, sada, mreza):
    tekst, _ = poruka(d, sada)
    if mreza == "ig":
        tekst = tekst.replace(f"Provjeri svoju ulicu: {SITE}", "Provjeri svoju ulicu: link u opisu profila")
    return tekst + "\n\n" + HASHTAGOVI


TOKEN = {"v": None}


def zovi(putanja, polja=None, metoda="POST", tiho=False):
    token = TOKEN["v"] or os.environ.get("META_TOKEN", "").strip()
    if not token:
        sys.exit("Nedostaje META_TOKEN (GitHub → Settings → Secrets and variables → Actions).")
    polja = dict(polja or {}, access_token=token)
    podaci = urllib.parse.urlencode(polja)
    if metoda == "GET":
        req = urllib.request.Request(API + putanja + "?" + podaci)
    else:
        req = urllib.request.Request(API + putanja, data=podaci.encode(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        if tiho:
            return None
        sys.exit(f"Meta {putanja} nije uspio: {e.code} {e.read().decode()[:400]}")


def nalozi():
    """Radi s ključem stranice, a i s ličnim ključem (tada uzme ključ stranice "Ostali bez")."""
    polja = "id,name,instagram_business_account{id,username}"
    stranica = zovi("me", {"fields": polja}, "GET", tiho=True)
    if stranica is None:
        stranice = zovi("me/accounts", {"fields": polja + ",access_token"}, "GET").get("data", [])
        stranica = next((x for x in stranice if "ostali bez" in x.get("name", "").lower()), None)
        if not stranica:
            sys.exit("Ključ nema pristup Facebook stranici \"Ostali bez\".")
        TOKEN["v"] = stranica["access_token"]
        print("Napomena: META_TOKEN je lični ključ; za trajni rad upišite ključ stranice.")
    ig = stranica.get("instagram_business_account") or {}
    return stranica["id"], stranica.get("name"), ig.get("id"), ig.get("username")


def cekaj_sliku(url, minuta=8):
    """GitHub Pages objavi novu sliku za minut-dva; čekamo dok ne bude dostupna."""
    kraj = time.time() + minuta * 60
    while time.time() < kraj:
        try:
            with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=20) as r:
                if r.status == 200:
                    return
        except Exception:
            pass
        time.sleep(15)
    sys.exit(f"Slika nije postala dostupna na {url}")


def objavljeno():
    return set(ZADNJE.read_text().split()) if ZADNJE.exists() else set()


def zapamti(kljuc):
    ZADNJE.write_text(" ".join(sorted(objavljeno() | {kljuc})) + "\n")


def main():
    a = sys.argv[1:]
    sada = datetime.now(TZ)
    d = json.loads(DATA.read_text(encoding="utf-8"))
    iso = dan_za(sada).isoformat()
    putanja = IG_DIR / f"{iso}.jpg"
    oznaka = f"{iso}-{'jutro' if sada.hour < 12 else 'vece'}"

    if a == ["--slika"]:
        slika(d, sada, putanja)
        print(opis(d, sada, "ig"))
        return
    if a == ["--provjeri"]:
        sid, ime, igid, igime = nalozi()
        print(f"Facebook stranica: {ime} ({sid})")
        print(f"Instagram: @{igime} ({igid})" if igid else "Instagram NIJE povezan sa stranicom.")
        return
    if a != ["--objavi"]:
        sys.exit(__doc__)
    if sada.hour < 7:
        print("Prerano, objava ide od 7:00.")
        return
    if 12 <= sada.hour < 20:
        print("Večernja objava ide od 20:00.")
        return
    gotovo = objavljeno()
    if {f"fb:{oznaka}", f"ig:{oznaka}"} <= gotovo:
        print("Već objavljeno:", oznaka)
        return
    sid, _ime, igid, _igime = nalozi()
    url = f"{SITE}/ig/{iso}.jpg?v={int(time.time())}"
    cekaj_sliku(f"{SITE}/ig/{iso}.jpg")

    if f"fb:{oznaka}" not in gotovo:
        fb = zovi(f"{sid}/photos", {"url": url, "caption": opis(d, sada, "fb")})
        zapamti(f"fb:{oznaka}")
        print("Objavljeno na Facebook:", fb.get("post_id") or fb.get("id"))

    if f"ig:{oznaka}" not in gotovo:
        if not igid:
            sys.exit("Instagram nije povezan s Facebook stranicom, preskačem Instagram.")
        kontejner = zovi(f"{igid}/media", {"image_url": url, "caption": opis(d, sada, "ig")})["id"]
        for _ in range(24):
            status = zovi(kontejner, {"fields": "status_code"}, "GET").get("status_code")
            if status == "FINISHED":
                break
            if status == "ERROR":
                sys.exit("Instagram nije prihvatio sliku.")
            time.sleep(5)
        objava = zovi(f"{igid}/media_publish", {"creation_id": kontejner})
        zapamti(f"ig:{oznaka}")
        print("Objavljeno na Instagram:", objava.get("id"))


if __name__ == "__main__":
    main()
