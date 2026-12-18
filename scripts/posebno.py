"""Ostali bez: posebne (jednokratne) objave na Facebook i Instagram.

  python scripts/posebno.py --slike            napravi slike u ig/posebno/ (ništa ne šalje)
  python scripts/posebno.py --uvod             objavi uvodni post (3 slike: ko smo i šta radimo)
  python scripts/posebno.py --story            objavi story (Instagram i Facebook)
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from instagram import (  # noqa: E402
    NAVY, SIG, WATER, WHITE, SOFT, SITE, ROOT, font, prelomi, zovi, nalozi, cekaj_sliku,
)

DIR = ROOT / "ig" / "posebno"
SVIJETLO = (223, 229, 245)
LINIJA = (34, 48, 90)

UVOD_OPIS = """Ko danas ostaje bez vode, struje, grijanja ili plina u Sarajevu?

Ostali bez svako jutro skuplja sve najave prekida u Kantonu Sarajevo na jedno mjesto: ViK, Elektroprivreda BiH, Toplane i Sarajevogas. Bez traženja po četiri stranice.

Svako jutro oko 7 h ovdje, na Facebooku i na Viber kanalu: ko danas ostaje bez.
Upiši svoju ulicu na stranici (link u opisu profila) i saznaj prije nego otvoriš česmu.

Zaprati i podijeli s komšijama.

#Sarajevo #KantonSarajevo #bezvode #bezstruje #OstaliBez"""


def znak(dr, x, y, vel):
    """Žuti kvadrat s kapi i munjom (isti znak kao na stranici)."""
    import math
    k = vel / 64

    def kub(p0, p1, p2, p3, n=24):
        return [tuple((1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t ** 2 * c + t ** 3 * d
                      for a, b, c, d in zip(p0, p1, p2, p3)) for t in (i / n for i in range(n + 1))]

    obris = kub((32, 12), (26, 20), (17, 30), (17, 39))
    obris += [(32 - 15 * math.cos(math.radians(a)), 39 + 15 * math.sin(math.radians(a))) for a in range(0, 181, 6)]
    obris += kub((47, 39), (47, 30), (38, 20), (32, 12))
    tacke = [(x + px * k, y + py * k) for px, py in obris]
    dr.rounded_rectangle((x, y, x + vel, y + vel), int(16 * k), fill=SIG)
    dr.line(tacke, fill=NAVY, width=max(2, int(5 * k)), joint="curve")
    munja = [(34, 26), (27, 37), (33, 37), (31, 46), (39, 34), (33, 34)]
    dr.polygon([(x + px * k, y + py * k) for px, py in munja], fill=NAVY)


def platno(w, h):
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (w, h), NAVY)
    return img, ImageDraw.Draw(img)


def tekst_blok(dr, x, y, tekst, f, sirina, boja, razmak):
    for ln in prelomi(dr, tekst, f, sirina):
        dr.text((x, y), ln, font=f, fill=boja)
        y += razmak
    return y


def podnozje(dr, W, H, M, broj=None):
    dr.line((M, H - 120, W - M, H - 120), fill=LINIJA, width=2)
    dr.text((M, H - 78), "ostalibez.github.io", font=font("InterTight.ttf", 34, 800), fill=SIG, anchor="lm")
    if broj:
        dr.text((W - M, H - 78), broj, font=font("Inter.ttf", 28, 600), fill=SOFT, anchor="rm")


def slajd1():
    W, H, M = 1080, 1350, 80
    img, dr = platno(W, H)
    znak(dr, M, 110, 120)
    dr.text((M + 150, 170), "Ostali bez", font=font("InterTight.ttf", 64, 800), fill=WHITE, anchor="lm")
    y = 380
    for red, boja in (("Ko danas", WHITE), ("ostaje bez", WHITE), ("vode i struje", SIG), ("u Sarajevu?", SIG)):
        dr.text((M, y), red, font=font("InterTight.ttf", 112, 800), fill=boja)
        y += 128
    y += 40
    tekst_blok(dr, M, y, "Sve najave prekida vode, struje, grijanja i plina u Kantonu Sarajevo, na jednom mjestu.",
               font("Inter.ttf", 38, 500), W - 2 * M, SVIJETLO, 54)
    podnozje(dr, W, H, M, "1 / 3")
    return img


def slajd2():
    W, H, M = 1080, 1350, 80
    img, dr = platno(W, H)
    dr.text((M, 120), "Šta radimo", font=font("InterTight.ttf", 88, 800), fill=WHITE)
    tekst_blok(dr, M, 250, "Četiri preduzeća objavljuju najave na četiri različite stranice. Mi ih čitamo umjesto tebe.",
               font("Inter.ttf", 36, 500), W - 2 * M, SVIJETLO, 50)
    stavke = [
        (WATER, "Voda", "ViK Sarajevo"),
        (SIG, "Struja", "Elektroprivreda BiH"),
        ((255, 138, 92), "Grijanje", "Toplane Sarajevo"),
        ((126, 224, 184), "Plin", "Sarajevogas"),
    ]
    y = 470
    for boja, naziv, izvor in stavke:
        dr.rounded_rectangle((M, y, W - M, y + 130), 22, fill=(17, 28, 56), outline=LINIJA, width=2)
        dr.rounded_rectangle((M + 28, y + 35, M + 88, y + 95), 14, fill=boja)
        dr.text((M + 120, y + 40), naziv, font=font("InterTight.ttf", 44, 800), fill=WHITE)
        dr.text((W - M - 30, y + 65), izvor, font=font("Inter.ttf", 30, 500), fill=SOFT, anchor="rm")
        y += 156
    tekst_blok(dr, M, y + 10, "Podatke osvježavamo svakih 30 minuta, uz link na originalnu objavu.",
               font("Inter.ttf", 32, 500), W - 2 * M, SOFT, 46)
    podnozje(dr, W, H, M, "2 / 3")
    return img


def slajd3():
    W, H, M = 1080, 1350, 80
    img, dr = platno(W, H)
    dr.text((M, 120), "Kako pratiti", font=font("InterTight.ttf", 88, 800), fill=WHITE)
    koraci = [
        ("1", "Svako jutro oko 7 h", "Ovdje, na Facebooku i na Viber kanalu: ko danas ostaje bez."),
        ("2", "Upiši svoju ulicu", "Na stranici ostalibez.github.io odmah vidiš ima li najave za danas ili sutra."),
        ("3", "Podijeli s komšijama", "Jedan klik za Viber ili WhatsApp, da niko ne ostane iznenađen."),
    ]
    y = 290
    for broj, naslov, opis in koraci:
        dr.ellipse((M, y, M + 84, y + 84), fill=SIG)
        dr.text((M + 42, y + 42), broj, font=font("InterTight.ttf", 46, 800), fill=NAVY, anchor="mm")
        dr.text((M + 120, y + 6), naslov, font=font("InterTight.ttf", 46, 800), fill=WHITE)
        y2 = tekst_blok(dr, M + 120, y + 70, opis, font("Inter.ttf", 32, 500), W - 2 * M - 120, SVIJETLO, 46)
        y = max(y + 150, y2) + 50
    dr.rounded_rectangle((M, H - 290, W - M, H - 170), 24, fill=SIG)
    dr.text((W // 2, H - 230), "Zaprati i ne ostani bez", font=font("InterTight.ttf", 46, 800), fill=NAVY, anchor="mm")
    podnozje(dr, W, H, M, "3 / 3")
    return img


def story():
    W, H, M = 1080, 1920, 90
    img, dr = platno(W, H)
    znak(dr, (W - 200) // 2, 260, 200)
    y = 580
    for red, boja in (("Ko danas", WHITE), ("ostaje bez", WHITE), ("vode i struje?", SIG)):
        dr.text((W // 2, y), red, font=font("InterTight.ttf", 116, 800), fill=boja, anchor="ma")
        y += 136
    y += 50
    for ln in prelomi(dr, "Svako jutro u 7 h: sve najave ViK-a, Elektroprivrede, Toplana i Sarajevogasa na jednom mjestu.",
                      font("Inter.ttf", 42, 500), W - 2 * M):
        dr.text((W // 2, y), ln, font=font("Inter.ttf", 42, 500), fill=SVIJETLO, anchor="ma")
        y += 60
    dr.rounded_rectangle((M, 1420, W - M, 1560), 30, fill=SIG)
    dr.text((W // 2, 1490), "Provjeri svoju ulicu", font=font("InterTight.ttf", 54, 800), fill=NAVY, anchor="mm")
    dr.text((W // 2, 1620), "ostalibez.github.io", font=font("InterTight.ttf", 46, 800), fill=WHITE, anchor="mm")
    dr.text((W // 2, 1690), "link u opisu profila", font=font("Inter.ttf", 34, 500), fill=SOFT, anchor="mm")
    return img


SLIKE = {"uvod-1.jpg": slajd1, "uvod-2.jpg": slajd2, "uvod-3.jpg": slajd3, "story.jpg": story}


def napravi():
    DIR.mkdir(parents=True, exist_ok=True)
    for ime, f in SLIKE.items():
        f().save(DIR / ime, "JPEG", quality=92)
        print("Napravljeno:", DIR / ime)


def url(ime):
    cekaj_sliku(f"{SITE}/ig/posebno/{ime}")
    return f"{SITE}/ig/posebno/{ime}?v={int(time.time())}"


def cekaj_kontejner(kid):
    for _ in range(24):
        status = zovi(kid, {"fields": "status_code"}, "GET").get("status_code")
        if status == "FINISHED":
            return
        if status == "ERROR":
            sys.exit("Instagram nije prihvatio sliku.")
        time.sleep(5)


def uvod():
    sid, _ime, igid, _ = nalozi()
    adrese = [url(f"uvod-{i}.jpg") for i in (1, 2, 3)]
    # Facebook: jedna objava s 3 slike
    fotke = [zovi(f"{sid}/photos", {"url": a, "published": "false"})["id"] for a in adrese]
    polja = {"message": UVOD_OPIS.replace("(link u opisu profila)", SITE)}
    for i, fid in enumerate(fotke):
        polja[f"attached_media[{i}]"] = '{"media_fbid":"%s"}' % fid
    print("Facebook uvod:", zovi(f"{sid}/feed", polja).get("id"))
    # Instagram: karusel s 3 slike
    djeca = []
    for a in adrese:
        kid = zovi(f"{igid}/media", {"image_url": a, "is_carousel_item": "true"})["id"]
        cekaj_kontejner(kid)
        djeca.append(kid)
    karusel = zovi(f"{igid}/media", {"media_type": "CAROUSEL", "children": ",".join(djeca), "caption": UVOD_OPIS})["id"]
    cekaj_kontejner(karusel)
    print("Instagram uvod:", zovi(f"{igid}/media_publish", {"creation_id": karusel}).get("id"))


def objavi_story():
    sid, _ime, igid, _ = nalozi()
    a = url("story.jpg")
    kid = zovi(f"{igid}/media", {"image_url": a, "media_type": "STORIES"})["id"]
    cekaj_kontejner(kid)
    print("Instagram story:", zovi(f"{igid}/media_publish", {"creation_id": kid}).get("id"))
    fid = zovi(f"{sid}/photos", {"url": a, "published": "false"})["id"]
    fb = zovi(f"{sid}/photo_stories", {"photo_id": fid}, tiho=True)
    print("Facebook story:", fb if fb else "Facebook nije prihvatio story (Instagram story je objavljen).")


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--slike"]:
        napravi()
    elif a == ["--uvod"]:
        uvod()
    elif a == ["--story"]:
        objavi_story()
    else:
        sys.exit(__doc__)
