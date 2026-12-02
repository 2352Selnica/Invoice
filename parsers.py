import pandas as pd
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
    filename = uploaded_file.name.lower() 
    
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
        elif filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(uploaded_file)
        elif filename.endswith('.pdf'):
            df = _parse_pdf_to_dataframe(uploaded_file)
        else:
            return _empty_document(uploaded_file.name)
    except Exception:
        return _empty_document(uploaded_file.name)

    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns:
            df[col] = 0 if col in ["kolicina", "cena"] else "-"
            
    if "kolicina" in df:
        df["kolicina"] = pd.to_numeric(df["kolicina"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    if "cena" in df:
        df["cena"] = pd.to_numeric(df["cena"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)

    postavke = df.to_dict("records")
    znesek_brez = df["cena"].sum() if "cena" in df else 0
    
    return {
        "st_dokumenta": uploaded_file.name,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": znesek_brez,
        "znesek_ddv": 0,
        "znesek_z_ddv": znesek_brez * 1.22,
        "postavke": postavke,
    }

def _empty_document(filename):
    return {
        "st_dokumenta": filename,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": 0,
        "znesek_ddv": 0,
        "znesek_z_ddv": 0,
        "postavke": [],
    }

def _parse_pdf_to_dataframe(pdf_file):
    rows = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                match = re.match(r'^(\d+)\s+(.*)', line)
                if match:
                    poz = match.group(1)
                    rest = match.group(2)
                    numbers = re.findall(r'\d+[.,]?\d*', rest)
                    if len(numbers) >= 3:
                        kolicina = numbers[-3]
                        cena = numbers[-2]
                        naziv = re.sub(r'\d+[.,]?\d*', '', rest).strip()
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
        return pd.DataFrame(columns=["poz", "sifra", "naziv", "kolicina", "em", "cena"])
    return pd.DataFrame(rows)
