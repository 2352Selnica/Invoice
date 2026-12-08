import pandas as pd
import pdfplumber
import re

def parse_pasted_text(text, doc_type="racun"):
    """
    Pametni parser za besedilo, prilepljeno iz ERP sistema.
    Prilagojen formatu: Pozicija, Kataloška, Naziv, Enota, Količina, Cena...
    """
    if not text:
        return _empty_document("Ročni vnos")
        
    lines = text.strip().split('\n')
    rows = []
    
    for line in lines:
        line = line.strip()
        if not line: continue
        
        # Poiščemo vrstice, ki se začnejo s pozicijo (npr. "1") in kataloško številko (npr. "452904")
        # Regex: ^(\d+) - pozicija, \s+ - presledki, (\d+) - kataloška, \s+(.+) - preostanek vrstice
        match = re.match(r'^(\d+)\s+(\d+)\s+(.+)$', line)
        if match:
            poz = int(match.group(1))
            kataloska = match.group(2)
            rest = match.group(3)
            
            # Poiščemo vse decimalke (npr. 50,00 ali 3,10)
            decimal_numbers = re.findall(r'\b\d+[.,]\d{2}\b', rest)
            
            if len(decimal_numbers) >= 2:
                try:
                    # Poiščemo enoto (KG, KOS, SC)
                    em_match = re.search(r'\b(KG|KOS|SC)\b', rest, re.IGNORECASE)
                    em = em_match.group(1).upper() if em_match else "KOS"
                    
                    # Logika za količino in ceno:
                    # Ker imamo različne tabele, je najbolj varno vzeti:
                    # 1. decimalko kot količino (npr. 50,00)
                    # predzadnjo decimalko kot ceno (npr. 3,10)
                    # (zadnja decimalka je ponavadi skupna vrednost postavke)
                    
                    kolicina = float(decimal_numbers[0].replace(',', '.'))
                    
                    if len(decimal_numbers) >= 3:
                        cena = float(decimal_numbers[-2].replace(',', '.'))
                    else:
                        cena = float(decimal_numbers[-1].replace(',', '.'))
                    
                    # Naziv: vzamemo vse od začetka preostanka do prve decimalke ali do enote
                    naziv = re.split(r'\b(?:KG|KOS|SC)\b', rest, flags=re.IGNORECASE)[0].strip()
                    # Počistimo morebitne začetne šumnike
                    naziv = re.sub(r'^[^\w]+', '', naziv).strip()
                    
                    rows.append({
                        "poz": poz,
                        "sifra": kataloska, 
                        "naziv": naziv if naziv else "Neznan artikel",
                        "kolicina": kolicina,
                        "em": em,
                        "cena": cena
                    })
                except Exception as e:
                    print(f"Napaka pri vrstici '{line}': {e}")
                    continue
                    
    # Izračun skupnih zneskov za glavo (za prikaz v karticah)
    skupaj_brez_ddv = sum([r["kolicina"] * r["cena"] for r in rows])
    
    return {
        "st_dokumenta": "Ročni vnos", 
        "datum": "-", 
        "dobavitelj": "Neznan", 
        "kupec": "Neznan",
        "znesek_brez_ddv": skupaj_brez_ddv, 
        "znesek_ddv": skupaj_brez_ddv * 0.22, 
        "znesek_z_ddv": skupaj_brez_ddv * 1.22, 
        "postavke": rows,
    }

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
            if doc_type == "racun":
                return _parse_racun_pdf(uploaded_file)
            else:
                return _empty_document(filename)
        else:
            return _empty_document(filename)
    except Exception as e:
        print(f"Napaka pri branju datoteke: {e}")
        return _empty_document(filename)

def _process_dataframe(df, filename):
    """Pomožna funkcija za branje Excel/CSV datotek"""
    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns: 
            df[col] = 0 if col in ["kolicina", "cena"] else "-"
            
    df["kolicina"] = pd.to_numeric(df["kolicina"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    df["cena"] = pd.to_numeric(df["cena"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    
    znesek_brez = (df["kolicina"] * df["cena"]).sum()
    
    return {
        "st_dokumenta": filename, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", 
        "znesek_brez_ddv": znesek_brez, "znesek_ddv": znesek_brez * 0.22, "znesek_z_ddv": znesek_brez * 1.22, 
        "postavke": df.to_dict("records")
    }

def _parse_racun_pdf(pdf_file):
    """Branje PDF računa"""
    rows = []
    znesek_za_placilo = 0.0
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text: continue
            
            # Iskanje skupnega zneska za plačilo
            matches = re.findall(r'(?:za plačilo|znesek za plačilo|skupaj)[^\d]*([\d.,]+)', text, re.IGNORECASE)
            if matches:
                raw = matches[-1].replace('.', '').replace(',', '.')
                try: 
                    znesek_za_placilo = float(raw)
                except: 
                    pass
            
            # Iskanje postavk (prilagojeno vašemu PDF formatu)
            lines = text.split('\n')
            for line in lines:
                # Poskusimo najti vrstice, ki imajo na začetku šifro in nato opis ter količino in ceno
                # Ta regex je narejen tako, da je fleksibilen glede na vaš PDF
                match = re.search(r'^\s*(\d{4,})\s+(.+?)\s+([\d.,]+)\s+(?:KOS|PCE|KG|A)\s+([\d.,]+)\s+([\d.,]+)', line)
                if match:
                    sifra = match.group(1)
                    naziv = match.group(2).strip()
                    kolicina = float(match.group(3).replace(',', '.'))
                    cena = float(match.group(4).replace(',', '.'))
                    
                    rows.append({
                        "poz": len(rows) + 1, 
                        "sifra": sifra, 
                        "naziv": naziv, 
                        "kolicina": kolicina, 
                        "em": "KOS", 
                        "cena": cena
                    })

    skupaj_brez_ddv = sum([r["kolicina"] * r["cena"] for r in rows])
    if znesek_za_placilo == 0 and rows: 
        znesek_za_placilo = skupaj_brez_ddv * 1.22
        
    return {
        "st_dokumenta": pdf_file.name, 
        "datum": "-", 
        "dobavitelj": "Neznan", 
        "kupec": "Neznan", 
        "znesek_brez_ddv": skupaj_brez_ddv, 
        "znesek_ddv": skupaj_brez_ddv * 0.22, 
        "znesek_z_ddv": znesek_za_placilo, 
        "postavke": rows
    }

def _empty_document(filename):
    """Vrne prazen dokument, če branje spodleti"""
    return {
        "st_dokumenta": filename, 
        "datum": "-", 
        "dobavitelj": "Neznan", 
        "kupec": "Neznan", 
        "znesek_brez_ddv": 0, 
        "znesek_ddv": 0, 
        "znesek_z_ddv": 0, 
        "postavke": []
    }
