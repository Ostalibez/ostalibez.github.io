"""Ostali bez: šalje dnevni pregled u Viber kanal (Viber Channels Post API).

Pokreće ga GitHub Actions (.github/workflows/viber.yml). Koristi samo standardnu Python biblioteku.
Ključ kanala čita iz tajne VIBER_TOKEN (GitHub → Settings → Secrets and variables → Actions).

  python scripts/viber.py --proba          samo ispiše poruku, ništa ne šalje
  python scripts/viber.py --objavi         objavi u kanal (jednom dnevno, prati viber_zadnje.txt)
  python scripts/viber.py --webhook URL    jednom, na početku: prijavi webhook kod Vibera
"""
import json
import os
import sys
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data.json"
ZADNJE = ROOT / "viber_zadnje.txt"
TZ = ZoneInfo("Europe/Sarajevo")
API = "https://chatapi.viber.com/pa/"
SITE = "https://ostalibez.github.io"
MAX_ULICA = 15
DANI = ["ponedjeljak", "utorak", "srijeda", "četvrtak", "petak", "subota", "nedjelja"]


def kratko(vrijeme):
    """09:00–12:00 -> 09–12, 09:00–12:30 ostaje 09–12:30"""
    return "–".join(t[:-3] if t.endswith(":00") else t for t in vrijeme.split("–"))


def poruka(d, sada):
    jutro = sada.hour < 12
    dan = sada.date() if jutro else sada.date() + timedelta(days=1)
    iso = dan.isoformat()
    redovi = []

    napomene = []
    try:
        az = datetime.strptime(d["azurirano"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ)
        if sada - az > timedelta(hours=3):
            napomene.append(f"podaci zadnji put osvježeni {az:%d.%m. u %H:%M}, moguće je da nešto nedostaje")
    except (KeyError, ValueError):
        napomene.append("nije poznato kad su podaci zadnji put osvježeni")
    if d.get("greske"):
        napomene.append("neki izvori trenutno nisu dostupni, provjerite i originalne objave")
    if napomene:
        redovi.append("Napomena: " + "; ".join(napomene) + ".")

    redovi.append(f"Ostali bez – {'danas' if jutro else 'sutra'}, {DANI[dan.weekday()]}, {dan:%d.%m.%Y}.")

    ulice_v = []
    for v in d.get("voda", []):
        if v.get("datum") == iso:
            ulice_v += [u for u in v.get("ulice", []) if u not in ulice_v]
    redovi.append("VODA: " + (", ".join(ulice_v) if ulice_v else "nema najava") + " (ViK)")

    # struja: općina -> ulica -> vremena, redoslijedom iz podataka
    opc = {}
    for o, ulica, _brojevi, datum, vrijeme in d.get("struja", []):
        if datum != iso:
            continue
        vr = opc.setdefault(o, {}).setdefault(ulica, [])
        if kratko(vrijeme) not in vr:
            vr.append(kratko(vrijeme))
    ukupno = sum(len(u) for u in opc.values())
    if ukupno:
        dijelovi, prikazano = [], 0
        for o, ulice in opc.items():
            stavke = []
            for ulica, vr in ulice.items():
                if prikazano == MAX_ULICA:
                    break
                stavke.append(f"{ulica} ({', '.join(vr)})")
                prikazano += 1
            if stavke:
                dijelovi.append(f"{o} – " + ", ".join(stavke))
        tekst = "; ".join(dijelovi)
        if ukupno > prikazano:
            tekst += f"; i još {ukupno - prikazano} ulica na stranici"
        redovi.append(f"STRUJA: {tekst} (EP BiH)")
    else:
        redovi.append("STRUJA: nema najava (EP BiH)")

    s = d.get("status", {})
    redovi.append(f"GRIJANJE: {s.get('grijanje', {}).get('tekst', 'nema podataka')}")
    redovi.append(f"PLIN: {s.get('plin', {}).get('tekst', 'nema podataka')}")
    if d.get("sponzor"):
        redovi.append(f"Sponzor: {d['sponzor']}")
    redovi.append(f"Provjeri svoju ulicu: {SITE}")
    return "\n".join(redovi), iso


def zovi(metoda, tijelo):
    token = os.environ.get("VIBER_TOKEN", "").strip()
    if not token:
        sys.exit("Nedostaje VIBER_TOKEN (GitHub → Settings → Secrets and variables → Actions).")
    req = urllib.request.Request(API + metoda, data=json.dumps(tijelo).encode(), method="POST",
                                 headers={"X-Viber-Auth-Token": token, "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        odg = json.loads(r.read().decode())
    if odg.get("status") != 0:
        sys.exit(f"Viber {metoda} nije uspio: {odg.get('status')} {odg.get('status_message')}")
    return odg


def superadmin():
    info = zovi("get_account_info", {})
    for m in info.get("members", []):
        if m.get("role") == "superadmin":
            return m["id"]
    sys.exit("Viber nije vratio superadmina kanala; ključ mora biti od glavnog administratora.")


def main():
    a = sys.argv[1:]
    if a[:1] == ["--webhook"] and len(a) == 2:
        zovi("set_webhook", {"url": a[1]})
        print("Webhook prijavljen.")
        return
    sada = datetime.now(TZ)
    d = json.loads(DATA.read_text(encoding="utf-8"))
    tekst, iso = poruka(d, sada)
    if a == ["--proba"]:
        print(tekst)
        return
    if a != ["--objavi"]:
        sys.exit(__doc__)
    if sada.hour < 7:
        print("Prerano, objava ide od 7:00.")
        return
    if 12 <= sada.hour < 20:
        print("Večernja objava ide od 20:00.")
        return
    oznaka = f"{iso} {'jutro' if sada.hour < 12 else 'vece'}"
    if ZADNJE.exists() and ZADNJE.read_text().strip() == oznaka:
        print("Već objavljeno:", oznaka)
        return
    zovi("post", {"from": superadmin(), "type": "text", "text": tekst})
    ZADNJE.write_text(oznaka + "\n")
    print("Objavljeno:", oznaka)


if __name__ == "__main__":
    main()
