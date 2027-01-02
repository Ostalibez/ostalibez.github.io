"""Ostali bez: od data.json pravi stranice koje Google može pročitati.

- u index.html upisuje današnje najave (između oznaka <!--s:...-->), da ih Google vidi bez JavaScripta
- pravi stranice /voda/, /struja/, /grijanje/, /plin/ i po jednu za svaku općinu (npr. /novi-grad/)
- pravi sitemap.xml

Pokreće se odmah poslije update.py. Rezultat zavisi samo od data.json i datuma,
pa kad se najave ne promijene, ni fajlovi se ne mijenjaju.
"""
import html
import json
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parent.parent
SITE = "https://ostalibez.github.io/"
TZ = ZoneInfo("Europe/Sarajevo")
TODAY = datetime.now(TZ).date()

DANI = ["ponedjeljak", "utorak", "srijeda", "četvrtak", "petak", "subota", "nedjelja"]
MJESECI = ["januara", "februara", "marta", "aprila", "maja", "juna", "jula", "augusta", "septembra",
           "oktobra", "novembra", "decembra"]
OPCINE = {
    "Centar": "centar", "Stari Grad": "stari-grad", "Novo Sarajevo": "novo-sarajevo", "Novi Grad": "novi-grad",
    "Ilidža": "ilidza", "Vogošća": "vogosca", "Hadžići": "hadzici", "Ilijaš": "ilijas", "Trnovo": "trnovo",
}
# za opise: "Koje ulice na Ilidži ostaju bez struje"
GDJE = {
    "Centar": "u Centru", "Stari Grad": "u Starom Gradu", "Novo Sarajevo": "u Novom Sarajevu", "Novi Grad": "u Novom Gradu",
    "Ilidža": "na Ilidži", "Vogošća": "u Vogošći", "Hadžići": "u Hadžićima", "Ilijaš": "u Ilijašu", "Trnovo": "u Trnovu",
}
# Neka od poznatijih naselja po općinama, da se stranica općine nađe i po imenu naselja
NASELJA = {
    "Centar": "Marijin Dvor, Koševo, Koševsko Brdo, Ciglane, Bjelave, Mejtaš, Breka, Gorica, Skenderija i Betanija",
    "Stari Grad": "Baščaršija, Vratnik, Kovači, Sedrenik, Bistrik, Alifakovac, Hrid i Bentbaša",
    "Novo Sarajevo": "Grbavica, Hrasno, Hrasno Brdo, Čengić Vila, Pofalići, Velešići, Kovačići i Dolac Malta",
    "Novi Grad": "Alipašino Polje, Otoka, Saraj Polje, Buća Potok, Nedžarići, Švrakino Selo, Mojmilo, Bačići, Rajlovac i dio Dobrinje",
    "Ilidža": "Stup, Hrasnica, Sokolović Kolonija, Butmir, Otes, Blažuj, Lužani, Osijek i dio Dobrinje",
    "Vogošća": "Semizovac, Svrake, Ugorsko, Kobilja Glava i Hotonj",
    "Hadžići": "Pazarić, Tarčin i Binježevo",
    "Ilijaš": "Podlugovi, Srednje, Misoča i Malešići",
    "Trnovo": "Dejčići, Umoljani i Presjenica",
}

VIBER = "https://invite.viber.com/?g2=AQABzJFgw37IZVehlhJE4lZyPgTrp8IJGab4Dc2HZgIVJnzn%2BHFh%2F5iW5XHlk3UN"
INSTA = "https://www.instagram.com/ostalibez/"

e = lambda s: html.escape(str(s or ""), quote=True)


def d(iso):
    return date.fromisoformat(iso)


def dan_dug(iso):
    x = d(iso)
    return f"{DANI[x.weekday()].capitalize()}, {x.day}. {MJESECI[x.month - 1]}"


def dan_kratko(iso):
    x = d(iso)
    return f"{DANI[x.weekday()]}, {x.day}. {x.month}."


def azurirano(data):
    try:
        x = datetime.strptime(data["azurirano"], "%Y-%m-%d %H:%M")
        return f"{x.day}. {x.month}. {x.year}. u {x:%H:%M}"
    except (KeyError, ValueError):
        return "nepoznato"


# ---------- dijelovi ----------

def voda_kartice(voda):
    out = []
    for v in voda:
        objava = v.get("objava", "")
        m = re.match(r"(\d{1,2})\.(\d{1,2})\.\d{4}\s+(\d{1,2}:\d{2})", objava)
        objava = f"{int(m[1])}. {int(m[2])}. u {m[3]}" if m else objava
        chips = "".join(f'<span class="chip">{e(u)}</span>' for u in v.get("ulice", []))
        out.append(
            f'<article class="vcard"><div class="vmeta">Radovi {e(dan_kratko(v["datum"]))} · objavljeno {e(objava)}</div>'
            f'<p>{e(v.get("naslov"))} {e(v.get("napomena"))}</p><div class="chips">{chips}</div>'
            f'<a class="src" href="{e(v.get("izvor"))}">Originalna objava ViK-a</a></article>')
    return "".join(out) or '<p class="prazno">ViK za danas i sutra nije objavio prekide vode.</p>'


def struja_redovi(rows, opcina=True):
    out = []
    for o, ulica, brojevi, datum, vrijeme in rows:
        o_td = f"<td>{e(o)}</td>" if opcina else ""
        out.append(f'<tr><td><b>{e(ulica)}</b></td>{o_td}<td>{e(brojevi)}</td>'
                   f'<td class="t">{e(vrijeme)}<div class="s">{e(dan_kratko(datum))}</div></td></tr>')
    return "".join(out)


def linkovi(trenutna=""):
    usluge = [("voda/", "Bez vode"), ("struja/", "Bez struje"), ("grijanje/", "Grijanje"), ("plin/", "Plin")]
    a = "".join(f'<a href="/{p}"{" aria-current=page" if p == trenutna else ""}>{t}</a>' for p, t in usluge)
    b = "".join(f'<a href="/{s}/"{" aria-current=page" if s + "/" == trenutna else ""}>{o}</a>' for o, s in OPCINE.items())
    return (f'<nav class="veze" aria-label="Najave po vrsti i općini"><div><h2>Po vrsti</h2><p>{a}</p></div>'
            f'<div><h2>Struja po općinama</h2><p>{b}</p></div></nav>')


CSS = """
:root{color-scheme:light;--sig:#ffd400;--water:#3d9bff;--alert:#c62a1d;--bg:#fff;--ink:#0a1226;--soft:#566079;--line:#e4e7ef;--panel:#f4f6fb;--nbg:#fff;--nline:#e4e7ef;--nink:#0a1226;--nsoft:#4b5672;--nsoft2:#5d6782;--foot:#f4f6fb}
:root[data-tema=dark]{color-scheme:dark;--alert:#ff8a80;--bg:#0d1530;--ink:#e9eefb;--soft:#9aa6c4;--line:#24305a;--panel:#121c3a;--nbg:#0a1226;--nline:#22305a;--nink:#fff;--nsoft:#b9c4e0;--nsoft2:#8f9bbd;--foot:#060c1c}
@media (prefers-color-scheme:dark){:root:not([data-tema=light]){color-scheme:dark;--alert:#ff8a80;--bg:#0d1530;--ink:#e9eefb;--soft:#9aa6c4;--line:#24305a;--panel:#121c3a;--nbg:#0a1226;--nline:#22305a;--nink:#fff;--nsoft:#b9c4e0;--nsoft2:#8f9bbd;--foot:#060c1c}}
*{box-sizing:border-box;min-width:0}
body{margin:0;background:var(--bg);color:var(--ink);font:17px/1.6 Inter,system-ui,sans-serif;overflow-x:clip}
a{color:inherit;text-underline-offset:3px}
a:focus-visible{outline:3px solid var(--sig);outline-offset:2px}
.vrh{background:var(--nbg);border-bottom:1px solid var(--nline);padding:0 max(5vw,16px)}
.vrh>div{max-width:1000px;margin:0 auto;min-height:64px;display:flex;align-items:center;justify-content:space-between;gap:16px}
.logo{display:flex;align-items:center;gap:10px;font:800 21px "Inter Tight",sans-serif;text-decoration:none;color:var(--nink);letter-spacing:-.02em}
.mark{width:34px;height:34px;border-radius:9px;background:var(--sig);display:grid;place-items:center}
.mark svg{width:20px;height:20px;fill:none;stroke:#0a1226;stroke-width:2.2;stroke-linecap:round;stroke-linejoin:round}
.trazi{font-size:15px;font-weight:700;background:var(--sig);color:#0a1226;text-decoration:none;border-radius:10px;padding:9px 14px}
main{max-width:1000px;margin:0 auto;padding:clamp(28px,5vw,56px) max(5vw,16px) 48px}
.put{font-size:14px;color:var(--soft);margin:0 0 10px}.put a{color:var(--soft)}
h1{font:800 clamp(30px,5vw,46px)/1.08 "Inter Tight",sans-serif;letter-spacing:-.02em;margin:0 0 12px}
.uvod{font-size:19px;max-width:66ch;margin:0 0 8px}
.azur{font-size:15px;color:var(--soft);margin:0 0 30px}
h2{font:700 23px/1.25 "Inter Tight",sans-serif;margin:34px 0 12px}
.vcard{border:1px solid var(--line);border-radius:16px;padding:18px 20px;margin:0 0 14px;background:var(--panel)}
.vmeta{font-size:14px;color:var(--soft)}
.vcard p{margin:6px 0}
.chips{display:flex;flex-wrap:wrap;gap:6px;margin:12px 0}
.chip{border:1px solid var(--line);background:var(--bg);border-radius:8px;padding:5px 10px;font-size:15px;font-weight:600}
.chip i{font-style:normal;font-weight:400;color:var(--soft);margin-left:6px}
.src{font-size:14px;color:var(--soft)}
.prazno{padding:18px 20px;border:1px dashed var(--line);border-radius:16px;color:var(--soft)}
.tbl{border:1px solid var(--line);border-radius:16px;overflow-x:auto}
table{width:100%;border-collapse:collapse;font-size:15px}
th{text-align:left;font-size:13px;color:var(--soft);font-weight:600;padding:12px 16px;border-bottom:1px solid var(--line)}
td{padding:12px 16px;border-bottom:1px solid var(--line);vertical-align:top}
tr:last-child td{border-bottom:0}
td.t{white-space:nowrap;font-weight:700}td .s{font-size:13px;color:var(--soft);font-weight:400}
.status{display:flex;gap:14px;align-items:flex-start;border:1px solid var(--line);border-radius:16px;padding:20px;background:var(--panel);font-size:18px}
.status b{display:block;font:800 24px "Inter Tight",sans-serif}
.status.ne b{color:var(--alert)}
.pitanja h3{font:700 18px/1.35 "Inter Tight",sans-serif;margin:22px 0 4px}
.pitanja p{margin:0;max-width:68ch}
.cta{margin:40px 0 0;border-radius:18px;background:#0a1226;color:#fff;padding:24px}
.cta h2{margin:0 0 6px;color:#fff}.cta p{margin:0 0 16px;color:#c8d1ea}
.cta a{display:inline-block;margin:0 10px 10px 0;border-radius:10px;padding:10px 16px;font-weight:700;text-decoration:none;background:var(--sig);color:#0a1226}
.cta a.alt{background:#ffffff1f;color:#fff}
.veze{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:24px;margin-top:40px;border-top:1px solid var(--line);padding-top:8px}
.veze h2{font-size:18px;margin:20px 0 10px}
.veze p{display:flex;flex-wrap:wrap;gap:8px;margin:0}
.veze a{border:1px solid var(--line);border-radius:9px;padding:6px 12px;font-size:15px;font-weight:600;text-decoration:none}
.veze a[aria-current]{background:var(--sig);border-color:var(--sig);color:#0a1226}
footer{background:var(--foot);border-top:1px solid var(--nline);color:var(--nsoft2);font-size:14px;padding:28px max(5vw,16px)}
footer>div{max-width:1000px;margin:0 auto}
footer p{margin:0 0 12px;max-width:70ch}
footer nav{display:flex;flex-wrap:wrap;gap:8px 22px}
footer a{color:var(--nink);text-decoration:none}
@media(max-width:640px){.veze{grid-template-columns:minmax(0,1fr)}
 table thead{display:none}table tr{display:grid;grid-template-columns:minmax(0,1fr) auto;column-gap:12px;padding:12px 16px;border-bottom:1px solid var(--line)}
 table tr:last-child{border-bottom:0}table td{border:0;padding:0;font-size:14px;color:var(--soft)}
 table td:first-child{font-size:16px;color:var(--ink)}table td.t{grid-column:2;grid-row:1 / span 3;text-align:right;color:var(--ink)}}
"""

LOGO = ('<svg viewBox="0 0 24 24"><path d="M12 2.8C9.6 6 5.5 10.6 5.5 14.6a6.5 6.5 0 0 0 13 0c0-4-4.1-8.6-6.5-11.8z"/></svg>')


def stranica(put, naslov, opis, h1, uvod, data, tijelo, pitanja, mrvica):
    url = SITE + put
    ld = {"@context": "https://schema.org", "@graph": [
        {"@type": "BreadcrumbList", "itemListElement": [
            {"@type": "ListItem", "position": 1, "name": "Ostali bez", "item": SITE},
            {"@type": "ListItem", "position": 2, "name": mrvica, "item": url}]},
        {"@type": "FAQPage", "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": re.sub("<[^>]+>", "", a)}}
            for q, a in pitanja]},
    ]}
    pit = "".join(f"<h3>{e(q)}</h3><p>{a}</p>" for q, a in pitanja)
    return f"""<!DOCTYPE html>
<html lang="bs">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(naslov)}</title>
<meta name="description" content="{e(opis)}">
<link rel="canonical" href="{url}">
<meta name="theme-color" content="#0a1226">
<meta property="og:type" content="website">
<meta property="og:locale" content="bs_BA">
<meta property="og:site_name" content="Ostali bez">
<meta property="og:title" content="{e(naslov)}">
<meta property="og:description" content="{e(opis)}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE}og.png">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Inter+Tight:wght@700;800&family=Inter:wght@400;600;700&display=swap" rel="stylesheet">
<script>try{{var t=localStorage.getItem("ostalibez-tema");if(t)document.documentElement.dataset.tema=t}}catch(e){{}}</script>
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>{CSS}</style>
</head>
<body>
<header class="vrh"><div><a class="logo" href="/"><span class="mark">{LOGO}</span>Ostali bez</a><a class="trazi" href="/#top">Pretraži svoju ulicu</a></div></header>
<main>
<p class="put"><a href="/">Ostali bez</a> › {e(mrvica)}</p>
<h1>{e(h1)}</h1>
<p class="uvod">{uvod}</p>
<p class="azur">Ažurirano {e(azurirano(data))}. Provjeravamo nove najave svakih 30 minuta.</p>
{tijelo}
<section class="pitanja"><h2>Česta pitanja</h2>{pit}</section>
<section class="cta"><h2>Saznaj prije komšija</h2><p>Svako jutro i veče šaljemo spisak ulica bez vode i struje za Sarajevo.</p><a href="{VIBER}">Pridruži se na Viberu</a><a class="alt" href="{INSTA}">Prati na Instagramu</a></section>
{linkovi(put)}
</main>
<footer><div><p>Nezavisan servis, nije povezan s ViK-om, Elektroprivredom BiH, Toplanama ni Sarajevogasom. Prikazujemo njihove javne najave, uz link na original.</p>
<nav aria-label="Pravne informacije"><a href="/">Sve najave</a><a href="/privatnost.html">Politika privatnosti</a><a href="/uslovi.html">Uslovi korištenja</a><a href="mailto:ostalibez@gmail.com">ostalibez@gmail.com</a></nav></div></footer>
</body>
</html>
"""


def tabela(rows, opcina=True):
    if not rows:
        return '<p class="prazno">Elektroprivreda BiH za danas i sutra nema najavljenih isključenja.</p>'
    th = "<th>Općina</th>" if opcina else ""
    return (f'<div class="tbl"><table><thead><tr><th>Ulica</th>{th}<th>Kućni brojevi</th><th>Kada</th></tr></thead>'
            f'<tbody>{struja_redovi(rows, opcina)}</tbody></table></div>')


def po_danima(rows, opcina=True):
    dani = sorted({r[3] for r in rows})
    if not dani:
        return tabela([], opcina)
    return "".join(f"<h2>{e(dan_dug(x))}</h2>{tabela([r for r in rows if r[3] == x], opcina)}" for x in dani)


def historija(dana=30):
    """Najave iz arhive za zadnjih `dana` dana (bez danas i budućih)."""
    od = (TODAY - timedelta(days=dana)).isoformat()
    struja, voda, status = {}, {}, {}
    for f in sorted((ROOT / "arhiva").glob("*.json")):
        dan = f.stem
        if not (od <= dan <= TODAY.isoformat()):
            continue
        try:
            a = json.loads(f.read_text("utf-8"))
        except ValueError:
            continue
        if dan < TODAY.isoformat():
            status[dan] = a.get("status", {})
        for r in a.get("struja", []):
            if od <= r[3] < TODAY.isoformat():
                struja[(r[0], r[1], r[3])] = r
        for v in a.get("voda", []):
            if od <= v.get("datum", "") < TODAY.isoformat():
                for u in v.get("ulice", []):
                    if len(u) > 2:
                        voda.setdefault(u, set()).add(v["datum"])
    return list(struja.values()), voda, status


def chips(items):
    return '<div class="chips">' + "".join(f'<span class="chip">{e(t)}<i>{e(n)}</i></span>' for t, n in items) + "</div>"


def napravi(data):
    voda = [v for v in data.get("voda", []) if v.get("datum", "") >= TODAY.isoformat()]
    struja = [r for r in data.get("struja", []) if r[3] >= TODAY.isoformat()]
    status = data.get("status", {})
    h_struja, h_voda, h_status = historija()
    stranice = {}

    # --- voda ---
    ulice_v = sorted({u for v in voda for u in v.get("ulice", [])})
    if voda:
        dani = sorted({v["datum"] for v in voda})
        tijelo = "".join(f"<h2>{e(dan_dug(x))}</h2>" + voda_kartice([v for v in voda if v["datum"] == x]) for x in dani)
        uvod = (f"ViK Sarajevo najavljuje prekid vodosnabdijevanja u {len(ulice_v)} "
                f"{'ulici' if len(ulice_v) % 10 == 1 and len(ulice_v) % 100 != 11 else 'ulica'}. "
                "Spisak je po danima, s linkom na originalnu objavu ViK-a.")
    else:
        tijelo = voda_kartice([])
        uvod = "Ovdje je spisak ulica u kojima ViK Sarajevo najavljuje prekid vode, po danima. Trenutno nema najava."
    if h_voda:
        naj = sorted(h_voda.items(), key=lambda x: (-len(x[1]), x[0]))[:24]
        tijelo += ("<h2>Ulice s najviše prekida u zadnjih 30 dana</h2>"
                   "<p>Po broju dana s najavom ViK-a. Ako je tvoja ulica ovdje, isplati se pratiti najave.</p>"
                   + chips([(u, f"{len(d)} {'dan' if len(d) % 10 == 1 and len(d) % 100 != 11 else 'dana'}") for u, d in naj]))
    stranice["voda/"] = stranica(
        "voda/", "Nestanak vode Sarajevo danas: koje ulice su bez vode",
        "Je li tvoja ulica na spisku? Ulice bez vode danas i sutra i kad se voda vraća, iz najava ViK-a. Provjera svakih 30 minuta.",
        "Nestanak vode u Sarajevu danas i sutra", uvod, data, tijelo,
        [("Zašto nema vode u mojoj ulici?",
          "Najčešće zbog popravke kvara na vodovodnoj mreži. ViK objavljuje ulice u kojima može doći do prekida, a voda se obično vraća poslijepodne, kad se radovi završe."),
         ("Koga zvati kad nema vode?",
          "Call centar ViK-a radnim danima od 7:30 do 20 h: 033 483 461. Nakon 20 h i vikendom: dispečerski centar ViK-a, 033/210-707."),
         ("Kad se voda vraća?",
          "ViK uglavnom navodi da normalizaciju očekuje po završetku radova, u poslijepodnevnim satima. Tačno vrijeme zavisi od kvara.")],
        "Voda")

    # --- struja ---
    n_ul = len({r[1] for r in struja})
    stranice["struja/"] = stranica(
        "struja/", "Nestanak struje Sarajevo danas: ulice i vrijeme",
        "Nema struje ili je tek najavljeno? Provjeri ulicu, kućni broj i od kad do kad traje isključenje. Najave Elektroprivrede BiH za sve općine.",
        "Isključenja struje u Sarajevu – najave po ulicama",
        (f"Elektroprivreda BiH najavljuje isključenja u {n_ul} ulica Kantona Sarajevo. Ispod su ulica, kućni brojevi i vrijeme."
         if struja else "Ovdje su planska isključenja struje Elektroprivrede BiH za Kanton Sarajevo. Trenutno nema najava."),
        data, po_danima(struja),
        [("Zašto isključuju struju?",
          "Planska isključenja su zbog radova na mreži: održavanje, zamjena opreme ili priključenje novih objekata. Elektroprivreda ih najavljuje unaprijed, po ulicama i kućnim brojevima."),
         ("Kako da znam da li je moja kuća na spisku?",
          "Nađi svoju ulicu u tabeli i provjeri kućni broj. Brže je na <a href=\"/#top\">početnoj stranici</a>: upišeš ulicu i odmah vidiš ima li najave."),
         ("Struje nema, a nema ni najave?",
          "Onda je vjerovatno kvar. Prijavi ga dežurnoj službi Elektroprivrede BiH, a komšijama javi preko prijave na našoj početnoj stranici.")],
        "Struja")

    # --- grijanje i plin ---
    for kljuc, put, naslov, opis, h1, ime, pitanja in [
        ("grijanje", "grijanje/", "Grijanje Sarajevo danas – radovi i zastoji Toplana | Ostali bez",
         "Ima li danas grijanja u Sarajevu? Stanje kotlovnica i obavijesti KJKP Toplane Sarajevo, provjereno svakih 30 minuta.",
         "Grijanje u Sarajevu danas", "Toplane Sarajevo",
         [("Zašto nema grijanja?", "Najčešće zbog kvara ili radova na kotlovnici ili toplovodu. Toplane objavljuju obavijest o radovima na svojoj stranici."),
          ("Kako prijaviti da nema grijanja?", "Pozovi dežurnu službu Toplana Sarajevo. Broj je na njihovoj stranici i na računu za grijanje. Javi i komšijama preko prijave kvara na <a href=\"/#prijave\">našoj početnoj stranici</a>."),
          ("Koliko traje popravka?", "Zavisi od kvara. Manji kvarovi na podstanici se obično otklone isti dan, a veći radovi na toplovodu mogu trajati duže. Toplane rok obično navode u obavijesti."),
          ("Šta znači \"Provjeri\"?", "Toplane trenutno imaju obavijest o radovima ili zastoju. Pročitaj je na njihovoj stranici da vidiš da li se odnosi na tvoje naselje.")]),
        ("plin", "plin/", "Nestanak plina Sarajevo danas – najave Sarajevogasa | Ostali bez",
         "Ima li danas prekida plina ili smanjenog pritiska u Sarajevu? Najave Sarajevogasa, provjerene svakih 30 minuta.",
         "Prekidi plina u Sarajevu danas", "Sarajevogas",
         [("Zašto nema plina ili je slab pritisak?", "Zbog radova na mreži ili kvara. Sarajevogas najave objavljuje u servisnim informacijama."),
          ("Plin se vratio, na šta da pazim?", "Prije paljenja provjeri da su svi ventili na šporetu i bojleru bili zatvoreni dok plina nije bilo. Ako uređaj ne pali ili gori nepravilno, ne petljaj sam, nego pozovi servisera ili Sarajevogas."),
          ("Ko objavljuje prekide plina u Sarajevu?", "KJKP Sarajevogas, u rubrici servisnih informacija na svojoj stranici. Mi tu rubriku provjeravamo svakih 30 minuta i ovdje pišemo ima li najave."),
          ("Osjetim miris plina, šta da radim?", "Ne pali svjetlo ni aparate, otvori prozore, zatvori ventil i izađi. Odmah pozovi dežurnu službu Sarajevogasa ili 123 (vatrogasci).")]),
    ]:
        s = status.get(kljuc, {})
        ok = s.get("ok", True)
        tijelo = (f'<div class="status{"" if ok else " ne"}"><div><b>{"Uredno" if ok else "Provjeri obavijest"}</b>'
                  f'{e(s.get("tekst", "Nema podataka."))} <a href="{e(s.get("izvor", ""))}">Stranica {ime}</a></div></div>')
        dani = sorted(h_status)[-14:]
        if dani:
            tijelo += (f"<h2>Zadnjih {len(dani)} dana</h2>"
                       + chips([(dan_kratko(x).capitalize(), "uredno" if h_status[x].get(kljuc, {}).get("ok", True) else "obavijest")
                                for x in reversed(dani)]))
        stranice[put] = stranica(put, naslov, opis, h1,
                                 f"Svakih 30 minuta provjeravamo obavijesti preduzeća {ime} i ovdje pišemo da li je sve uredno.",
                                 data, tijelo, pitanja, kljuc.capitalize())

    # --- općine ---
    for o, slug in OPCINE.items():
        rows = [r for r in struja if r[0] == o]
        n = len({r[1] for r in rows})
        uvod = (f"Elektroprivreda BiH najavljuje isključenja struje u {n} "
                f"{'ulici' if n % 10 == 1 and n % 100 != 11 else 'ulica'} općine {o}. Ispod su ulica, kućni brojevi i vrijeme."
                if rows else f"Za općinu {o} trenutno nema najavljenih isključenja struje za danas i sutra.")
        uvod += ' Prekide vode ViK objavljuje po ulicama, bez općine, pa su na stranici <a href="/voda/">Bez vode</a>.'
        tijelo = po_danima(rows, opcina=False)
        ranije = {}
        for r in h_struja:
            if r[0] == o:
                ranije[r[1]] = max(ranije.get(r[1], ""), r[3])
        if ranije:
            zadnje = sorted(ranije.items(), key=lambda x: (x[1], x[0]), reverse=True)[:40]
            tijelo += (f"<h2>Ranija isključenja u općini {e(o)}</h2>"
                       f"<p>Ulice u kojima je Elektroprivreda najavila isključenje u zadnjih 30 dana, s datumom zadnjeg.</p>"
                       + chips([(u, f"{d(x).day}. {d(x).month}.") for u, x in zadnje]))
        tijelo += (f"<h2>Općina {e(o)}</h2><p>Stranica pokriva cijelu općinu {e(o)}, uključujući naselja {e(NASELJA[o])}. "
                   "Elektroprivreda najave objavljuje po ulicama i kućnim brojevima, pa je najsigurnije potražiti svoju ulicu "
                   '<a href="/#top">na početnoj stranici</a>.</p>')
        stranice[slug + "/"] = stranica(
            slug + "/", f"Nestanak struje {o if 'Sarajevo' in o else o + ' Sarajevo'} danas: spisak ulica",
            f"Koje ulice {GDJE[o]} ostaju bez struje danas i sutra? Kućni brojevi i tačno vrijeme, iz najava Elektroprivrede BiH.",
            f"Nestanak struje – {o}", uvod, data, tijelo,
            [(f"Gdje vidjeti isključenja struje za {o}?",
              f"Elektroprivreda BiH objavljuje planska isključenja po općinama. Ovdje su izdvojena samo ona za općinu {o}, osvježena svakih 30 minuta."),
             ("Šta ako moje ulice nema na spisku?",
              "Onda za tvoju ulicu nema najave. Ako struje ipak nema, vjerovatno je kvar: prijavi ga dežurnoj službi Elektroprivrede.")],
            o)
    return stranice, voda, struja


def u_index(data, voda, struja):
    p = ROOT / "index.html"
    s = p.read_text("utf-8")
    dijelovi = {
        "voda": voda_kartice(voda),
        "struja": struja_redovi(struja[:15]),
        "nv": str(len({u for v in voda for u in v.get("ulice", [])})),
        "ns": str(len({r[1] for r in struja})),
        "upd": e("ažurirano " + azurirano(data)),
    }
    for k, v in dijelovi.items():
        s = re.sub(rf"<!--s:{k}-->.*?<!--/s:{k}-->", lambda m: f"<!--s:{k}-->{v}<!--/s:{k}-->", s, flags=re.S)
    p.write_text(s, "utf-8")


def sitemap(data, puti):
    dan = (data.get("azurirano") or TODAY.isoformat())[:10]
    redovi = [f"  <url><loc>{SITE}</loc><lastmod>{dan}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>"]
    for put in puti:
        pr = "0.8" if put in ("voda/", "struja/") else "0.6"
        redovi.append(f"  <url><loc>{SITE}{put}</loc><lastmod>{dan}</lastmod><changefreq>hourly</changefreq><priority>{pr}</priority></url>")
    for put in ("privatnost.html", "uslovi.html"):
        redovi.append(f"  <url><loc>{SITE}{put}</loc><changefreq>yearly</changefreq><priority>0.3</priority></url>")
    (ROOT / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n'
                                      '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                                      + "\n".join(redovi) + "\n</urlset>\n", "utf-8")


def main():
    data = json.loads((ROOT / "data.json").read_text("utf-8"))
    stranice, voda, struja = napravi(data)
    for put, sadrzaj in stranice.items():
        f = ROOT / put / "index.html"
        f.parent.mkdir(exist_ok=True)
        f.write_text(sadrzaj, "utf-8")
    u_index(data, voda, struja)
    sitemap(data, list(stranice))
    print(f"Stranice: {len(stranice)}, voda {len(voda)} najava, struja {len(struja)} redova.")


if __name__ == "__main__":
    main()
