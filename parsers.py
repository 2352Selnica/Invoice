import pandas as pd
import io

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
    Prebere naloženo datoteko (CSV ali Excel) in vrne slovar v formatu, ki ga pričakuje matcher.
    """
    if uploaded_file.name.endswith('.csv'):
        df = pd.read_csv(uploaded_file)
    else:
        df = pd.read_excel(uploaded_file)
        
    # Preimenuj stolpce, da ustrezajo pričakovanemu formatu (prilagodite glede na vaše datoteke)
    # Predpostavimo, da datoteka vsebuje stolpce: poz, sifra, naziv, kolicina, em, cena, ddv
    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns:
            # Če manjka, nastavi privzeto vrednost, da ne pride do napake
            df[col] = 0 if col in ["kolicina", "cena", "ddv"] else "-"
            
    postavke = df.to_dict("records")
    
    return {
        "st_dokumenta": uploaded_file.name,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": df["cena"].sum() if "cena" in df else 0,
        "znesek_ddv": 0,
        "znesek_z_ddv": df["cena"].sum() if "cena" in df else 0,
        "postavke": postavke,
    }
