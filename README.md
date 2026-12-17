# Ostali bez

Najave prekida vode, struje, grijanja i plina u Kantonu Sarajevo, na jednom mjestu.

Stranica: https://tronsanda-glitch.github.io/ostalibez/

## Kako radi

- `scripts/update.py` svakih 30 minuta (GitHub Actions, `.github/workflows/osvjezi.yml`) čita javne objave
  ViK-a, Elektroprivrede BiH, Toplana i Sarajevogasa i piše `data.json`.
- `index.html` čita `data.json` i prikazuje najave, s pretragom po ulici.
- `arhiva/` čuva stanje za svaki dan (za statistike i stranice po ulicama).
- Ako neki izvor ne uspije, ostaju stari podaci za taj izvor, a greška se upiše u `data.json` pod `greske`.

Ručno pokretanje: na GitHubu, Actions → Osvježi najave → Run workflow.

Nezavisan servis, nije povezan ni s jednim komunalnim preduzećem.
