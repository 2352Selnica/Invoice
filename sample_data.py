"""
Testni podatki - ekstrahirani iz priloženih datotek:
- Naročilnica P26-07237-01/112126
- Prejemnica PR2601-08478
- Račun 12643701
"""

# --- NAROČILNICA (P26-07237-01/112126) ---
NAROCILNICA = {
    "st_dokumenta": "P26-07237-01/112126",
    "datum": "2026-06-01",
    "dobavitelj": "Sanolabor d.d.",
    "kupec": "UKC Maribor",
    "znesek_brez_ddv": 5655.33,
    "znesek_ddv": 815.54,
    "znesek_z_ddv": 6470.87,
    "postavke": [
        # poz, sifra, naziv, kolicina, em, cena_brez_ddv, ddv_stopnja
        {"poz": 1, "sifra": "901323", "naziv": "Krtača z detergentom (OP) Dilamed",
         "kolicina": 800, "em": "KOS", "cena": 0.3990, "ddv": 22},
        {"poz": 2, "sifra": "6635", "naziv": "IOBAN 2 (10X20) a10",
         "kolicina": 3, "em": "SC", "cena": 84.3810, "ddv": 22},
        {"poz": 3, "sifra": "6658", "naziv": "IOBAN 2 (74X74) STERI-DROPE a5",
         "kolicina": 4, "em": "SC", "cena": 156.5000, "ddv": 22},
        {"poz": 4, "sifra": "SVC2510", "naziv": "ROKAVICA OVIRNICA SALVACEL L",
         "kolicina": 40, "em": "KOS", "cena": 12.5000, "ddv": 22},
        {"poz": 5, "sifra": "SVC2500", "naziv": "ROKAVICA OVIRNICA SALVACEL M",
         "kolicina": 48, "em": "KOS", "cena": 11.0000, "ddv": 22},
        {"poz": 6, "sifra": "1680", "naziv": "OBLIŽ I.V. TEGADERM Advanced 3,8x4,5cm a100",
         "kolicina": 1, "em": "SC", "cena": 135.5200, "ddv": 9.5},
        {"poz": 7, "sifra": "1633", "naziv": "OBLIŽ I.V. TEGADERM 7x8,5cm (sc=100kos)",
         "kolicina": 100, "em": "KOS", "cena": 0.6595, "ddv": 9.5},
        {"poz": 8, "sifra": "1658R", "naziv": "OBLIŽ TEGADERM CHG 10x12cm (sc=25kos)",
         "kolicina": 150, "em": "KOS", "cena": 9.5554, "ddv": 9.5},
        {"poz": 9, "sifra": "1657R", "naziv": "OBLIŽ TEGADERM CHG 8,5x11,5cm (sc=25kos)",
         "kolicina": 150, "em": "KOS", "cena": 9.5554, "ddv": 9.5},
        {"poz": 10, "sifra": "717440", "naziv": "TRAK EUROSUTURE 6x100mm (sc=50x10=500kos)",
         "kolicina": 1500, "em": "KOS", "cena": 0.2406, "ddv": 9.5},
    ],
}

# --- PREVZEMNICA (PR2601-08478) ---
# Prejemnica v PDF-ju nima nazivov, zato uporabimo šifre iz naročilnice
PREVZEMNICA = {
    "st_dokumenta": "PR2601-08478",
    "datum": "2026-05-15",
    "postavke": [
        {"poz": 1, "sifra": "901323", "naziv": "Krtača z detergentom", "kolicina": 800, "em": "KOS"},
        {"poz": 2, "sifra": "6635",   "naziv": "IOBAN 2 (10X20)",       "kolicina": 3,   "em": "SC"},
        {"poz": 3, "sifra": "6658",   "naziv": "IOBAN 2 (74X74)",       "kolicina": 4,   "em": "SC"},
        {"poz": 4, "sifra": "SVC2510","naziv": "ROKAVICA SALVACEL L",   "kolicina": 40,  "em": "KOS"},
        {"poz": 5, "sifra": "SVC2500","naziv": "ROKAVICA SALVACEL M",   "kolicina": 48,  "em": "KOS"},
        {"poz": 6, "sifra": "1680",   "naziv": "TEGADERM Advanced",     "kolicina": 1,   "em": "SC"},
        {"poz": 7, "sifra": "1633",   "naziv": "TEGADERM 7x8,5",        "kolicina": 100, "em": "KOS"},
        {"poz": 8, "sifra": "1658R",  "naziv": "TEGADERM CHG 10x12",    "kolicina": 150, "em": "KOS"},
        {"poz": 9, "sifra": "1657R",  "naziv": "TEGADERM CHG 8,5x11,5", "kolicina": 150, "em": "KOS"},
        {"poz": 10, "sifra": "717440", "naziv": "TRAK EUROSUTURE",      "kolicina": 1500,"em": "KOS"},
    ],
}

# --- RAČUN (12643701) ---
RACUN = {
    "st_dokumenta": "12643701",
    "datum": "2026-06-03",
    "dobavitelj": "Sanolabor d.d.",
    "kupec": "UKC Maribor",
    "znesek_brez_ddv": 5330.52,
    "znesek_ddv": 784.70,
    "znesek_z_ddv": 6115.21,
    "postavke": [
        {"poz": 1, "sifra": "500000766000", "naziv": "ŠČETKA ZA KIR. UMIV. ROK KLORHEKSIDIN",
         "kolicina": 20, "em": "SC", "cena": 19.4712, "ddv": 22},
        {"poz": 2, "sifra": "112800673000", "naziv": "IOBAN 2 15X20 CM INCIZ.",
         "kolicina": 3, "em": "SC", "cena": 102.9448, "ddv": 22},
        {"poz": 3, "sifra": "112840438000", "naziv": "IOBAN 2 74X74 CM INCIZ.",
         "kolicina": 4, "em": "SC", "cena": 190.9300, "ddv": 22},
        {"poz": 4, "sifra": "111097196000", "naziv": "ROKAVICA ZAŠČ. SALVACEL V LELCRO",
         "kolicina": 40, "em": "KOS", "cena": 15.2500, "ddv": 22},
        {"poz": 5, "sifra": "111097197000", "naziv": "ROKAVICA ZAŠČ. SALVACEL M VELCRO",
         "kolicina": 48, "em": "KOS", "cena": 13.4200, "ddv": 22},
        {"poz": 6, "sifra": "110108146000", "naziv": "OBLIŽ I.V. TEGADERM ADVANCED 3,8X4,5",
         "kolicina": 1, "em": "SC", "cena": 148.3944, "ddv": 9.5},
        {"poz": 7, "sifra": "112842775000", "naziv": "OBLIŽ I.V. TEGADERM IV 7X8,5",
         "kolicina": 1, "em": "SC", "cena": 72.2152, "ddv": 9.5},
        {"poz": 8, "sifra": "110105311000", "naziv": "OBLIŽ I.V. TEGADERM CHG 10X12",
         "kolicina": 6, "em": "SC", "cena": 261.5790, "ddv": 9.5},
        {"poz": 9, "sifra": "110105249000", "naziv": "OBLIŽ I.V. TEGADERM CHG 8,5X11,5",
         "kolicina": 6, "em": "SC", "cena": 261.5790, "ddv": 9.5},
        {"poz": 10, "sifra": "110108055000", "naziv": "TRAK EUROSUTURE 6X100 MM",
         "kolicina": 3, "em": "SC", "cena": 13.1728, "ddv": 9.5},
    ],
}
