import pandas as pd
import io
import pdfplumber
import re

def load_narocilnica(source="sample"):
    from sample_data import NAROCILNICA
    return NAROCILNICA

def load_prevzemnica(source="sample"):
    from sample_data import PREVZEMNICA
    return PREVZEMNICA

def load_racun(source="sample"):
    from sample_data import RACUN
    return RACUN

def parse_uploaded_file(uploaded_file, doc_type="racun"):
    """
    Prebere naloženo datoteko (CSV, Excel ali PDF) in vrne slovar v formatu, ki ga pričakuje matcher.
    """
    if uploaded_file.name.endswith('.csv'):
        df = pd.read_csv(uploaded_file)
    elif uploaded_file.name.endswith('.xlsx'):
        df = pd.read_excel(uploaded_file)
    elif uploaded_file.name.endswith('.pdf'):
        df = _parse_pdf_to_dataframe(uploaded_file)
    else:
        raise ValueError("Nepodprt format datoteke. Uporabite CSV, XLSX ali PDF.")

    # Preimenuj stolpce, da ustrezajo pričakovanemu formatu
    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns:
            df[col] = 0 if col in ["kolicina", "cena"] else "-"
            
    # Pretvori količino in ceno v numerične vrednosti (počisti morebitne nize)
    if "kolicina" in df:
        df["kolicina"] = pd.to_numeric(df["kolicina"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    if "cena" in df:
        df["cena"] = pd.to_numeric(df["cena"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)

    postavke = df.to_dict("records")
    
    # Poskusi izluščiti zneske iz PDF-ja, če so na voljo
    znesek_brez = df["cena"].sum() if "cena" in df else 0
    
    return {
        "st_dokumenta": uploaded_file.name,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": znesek_brez,
        "znesek_ddv": 0,
        "znesek_z_ddv": znesek_brez * 1.22, # Groba ocena, če ne najdemo pravega zneska
        "postavke": postavke,
    }

def _parse_pdf_to_dataframe(pdf_file):
    """
    Poskuša prebrati PDF in izluščiti tabelo postavk.
    """
    rows = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue
            
            # Razbij besedilo v vrstice
            lines = text.split('\n')
            
            # Preprost heuristični pristop: iščemo vrstice, ki se začnejo s številko (pozicija)
            # in vsebujejo vsaj eno številko (količino/ceno)
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                # Vzorec za začetek vrstice: številka (poz), presledek, nato besedilo
                # Primer: "1 500000766000 ŠČETKA ZA KIR. UMIV. ROK KLORHEKSIDIN 40 KOS ..."
                match = re.match(r'^(\d+)\s+(.*)', line)
                if match:
                    poz = match.group(1)
                    rest = match.group(2)
                    
                    # Poskusi najti količino in ceno na koncu vrstice
                    # Poišči zadnje tri številke (pogosto so to količina, cena brez DDV, cena z DDV)
                    numbers = re.findall(r'\d+[.,]?\d*', rest)
                    if len(numbers) >= 3:
                        # Vzamemo zadnje tri številke kot količino, ceno brez DDV in ceno z DDV
                        # To je zelo groba ocena, ki deluje za vaš testni PDF
                        kolicina = numbers[-3]
                        cena = numbers[-2]
                        
                        # Odstrani številke z začetka in konca, da dobimo naziv
                        naziv = re.sub(r'\d+[.,]?\d*', '', rest).strip()
                        # Počisti morebitne ostanke
                        naziv = re.sub(r'\s+', ' ', naziv).strip()
                        
                        rows.append({
                            "poz": int(poz),
                            "sifra": "-",
                            "naziv": naziv if naziv else "Neznan artikel",
                            "kolicina": kolicina,
                            "em": "KOS",
                            "cena": cena,
                        })
                        
    if not rows:
        # Če ne najdemo ničesar, vrni prazen DataFrame s pričakovanimi stolpci
        return pd.DataFrame(columns=["poz", "sifra", "naziv", "kolicina", "em", "cena"])
        
    return pd.DataFrame(rows)
