import pandas as pd
import pdfplumber
import re

def parse_uploaded_file(uploaded_file, doc_type="racun"):
    filename = uploaded_file.name.lower()
    
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
            return _process_dataframe(df, uploaded_file.name)
        elif filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(uploaded_file)
            return _process_dataframe(df, uploaded_file.name)
        elif filename.endswith('.pdf'):
            if doc_type == "narocilnica":
                return _parse_narocilnica_pdf(uploaded_file)
            elif doc_type == "prevzemnica":
                return _parse_prevzemnica_pdf(uploaded_file)
            else:
                return _parse_racun_pdf(uploaded_file)
        else:
            return _empty_document(uploaded_file.name)
    except Exception as e:
        print(f"Napaka pri branju: {e}")
        return _empty_document(uploaded_file.name)

def _process_dataframe(df, filename):
    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns:
            df[col] = 0 if col in ["kolicina", "cena"] else "-"
            
    df["kolicina"] = pd.to_numeric(df["kolicina"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    df["cena"] = pd.to_numeric(df["cena"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)

    znesek_brez = df["cena"].sum() if "cena" in df else 0
    
    return {
        "st_dokumenta": filename,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": znesek_brez,
        "znesek_ddv": 0,
        "znesek_z_ddv": znesek_brez * 1.22,
        "postavke": df.to_dict("records"),
    }

# --- PARSER ZA NAROČILNICO ---
def _parse_narocilnica_pdf(pdf_file):
    rows = []
    znesek_za_placilo = 0.0
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text: continue
            
            # Iskanje skupnega zneska
            matches = re.findall(r'(?:vrednost naročila z ddv|skupaj z ddv)[^\d]*([\d.,]+)', text, re.IGNORECASE)
            if matches:
                raw = matches[-1].replace('.', '').replace(',', '.')
                try: znesek_za_placilo = float(raw)
                except: pass

            lines = text.split('\n')
            for line in lines:
                # Vzorec za naročilnico: "1 Krtača z detergentom (OP) Dilamed... 800,000 0,3990 319,20"
                # Poiščemo vrstice, ki se začnejo s številko in imajo vsaj 2 decimalki na koncu
                match = re.match(r'^(\d+)\s+(.+?)\s+(\d+[.,]\d+)\s+(\d+[.,]\d+)\s+(\d+[.,]\d+)', line.strip())
                if match:
                    poz = int(match.group(1))
                    naziv = match.group(2).strip()
                    kolicina = float(match.group(3).replace(',', '.'))
                    cena = float(match.group(4).replace(',', '.'))
                    
                    # Če je naziv predolg, ga skrajšamo
                    if len(naziv) > 80: naziv = naziv[:77] + "..."
                    
                    rows.append({
                        "poz": poz, "sifra": "-", "naziv": naziv, 
                        "kolicina": kolicina, "em": "KOS", "cena": cena
                    })

    if znesek_za_placilo == 0 and rows:
        znesek_za_placilo = sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22

    return {
        "st_dokumenta": pdf_file.name, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]),
        "znesek_ddv": 0, "znesek_z_ddv": znesek_za_placilo, "postavke": rows,
    }

# --- PARSER ZA PREVZEMNICO ---
def _parse_prevzemnica_pdf(pdf_file):
    rows = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text: continue
            
            lines = text.split('\n')
            for line in lines:
                # Vzorec za prevzemnico: "1 123739 310003" (samo poz, sifra, konto)
                # Ker prevzemnica nima nazivov, bomo vzeli samo šifre in količine
                match = re.match(r'^(\d+)\s+(\d+)\s+(\d+)', line.strip())
                if match:
                    poz = int(match.group(1))
                    sifra = match.group(2)
                    rows.append({
                        "poz": poz, "sifra": sifra, "naziv": f"Artikel {sifra}", 
                        "kolicina": 1.0, "em": "KOS", "cena": 0.0
                    })

    return {
        "st_dokumenta": pdf_file.name, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": 0, "znesek_ddv": 0, "znesek_z_ddv": 0, "postavke": rows,
    }

# --- PARSER ZA RAČUN ---
def _parse_racun_pdf(pdf_file):
    rows = []
    znesek_za_placilo = 0.0
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text: continue
            
            # 1. Znesek
            matches = re.findall(r'(?:za plačilo|znesek za plačilo)[^\d]*([\d.,]+)', text, re.IGNORECASE)
            if matches:
                raw = matches[-1].replace('.', '').replace(',', '.')
                try: znesek_za_placilo = float(raw)
                except: pass
            
            # 2. Postavke
            lines = text.split('\n')
            for line in lines:
                # Vzorec: "1 500000766000 ŠČETKA ZA KIR. UMIV. ROK KLORHEKSIDIN 40 KOSSC 20,00 15,9600..."
                # Poiščemo vrstice, ki se začnejo s številko, imajo šifro (12 števk) in vsebujejo količino ter ceno
                match = re.match(r'^(\d+)\s+(\d{12})\s+(.+?)\s+(\d+[.,]?\d*)\s*(?:KOS|SC)\s+(\d+[.,]?\d*)\s+(\d+[.,]?\d*)', line.strip())
                if match:
                    poz = int(match.group(1))
                    sifra = match.group(2)
                    naziv = match.group(3).strip()
                    kolicina = float(match.group(5).replace(',', '.')) if match.group(5) else 1.0
                    cena = float(match.group(6).replace(',', '.')) if match.group(6) else 0.0
                    
                    rows.append({
                        "poz": poz, "sifra": sifra, "naziv": naziv, 
                        "kolicina": kolicina, "em": "KOS", "cena": cena
                    })

    if znesek_za_placilo == 0 and rows:
        znesek_za_placilo = sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22

    return {
        "st_dokumenta": pdf_file.name, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]),
        "znesek_ddv": 0, "znesek_z_ddv": znesek_za_placilo, "postavke": rows,
    }

def _empty_document(filename):
    return {"st_dokumenta": filename, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", "znesek_brez_ddv": 0, "znesek_ddv": 0, "znesek_z_ddv": 0, "postavke": []}
