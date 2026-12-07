import pandas as pd
import pdfplumber
import re

def parse_pasted_text(text, doc_type="racun"):
    """
    Pametni parser za besedilo, prilepljeno iz ERP sistema.
    """
    lines = text.strip().split('\n')
    rows = []
    
    for line in lines:
        line = line.strip()
        if not line: continue
        
        # Poiščemo vrstice, ki se začnejo s številko (npr. "1", "2", ...)
        match = re.match(r'^(\d+)\s+(.+)$', line)
        if match:
            poz = int(match.group(1))
            rest = match.group(2)
            
            # Ker ima ERP vedno enake stolpce, vemo, da je cena zadnja številka z decimalko,
            # količina pa prva številka z decimalko za besedo KOS.
            # Poiščemo vse številke z decimalko (npr. 320,00 ali 0,38 ali 131,40)
            decimal_numbers = re.findall(r'\b\d+[.,]\d{2}\b', rest)
            
            if len(decimal_numbers) >= 2:
                try:
                    # Količina je običajno prva decimalka (npr. 320,00)
                    kolicina = float(decimal_numbers[0].replace(',', '.'))
                    
                    # Cena je zadnja decimalka v vrstici (npr. 131,40)
                    cena = float(decimal_numbers[-1].replace(',', '.'))
                    
                    # Naziv artikla: poiščemo vse med šifro (druga številka) in besedo KOS
                    # Najprej odstranimo začetno šifro (npr. 444383)
                    rest_brez_sifre = re.sub(r'^\d+\s+', '', rest)
                    
                    # Vzamemo vse do besede "KOS"
                    naziv_match = re.match(r'^(.*?)\s+KOS', rest_brez_sifre)
                    if naziv_match:
                        naziv = naziv_match.group(1).strip()
                    else:
                        # Če ni KOS, vzamemo vse do prve številke
                        naziv = re.sub(r'\d+[.,]?\d*', '', rest_brez_sifre).strip()
                    
                    if not naziv: naziv = "Neznan artikel"
                    
                    rows.append({
                        "poz": poz,
                        "sifra": "-", 
                        "naziv": naziv,
                        "kolicina": kolicina,
                        "em": "KOS",
                        "cena": cena
                    })
                except Exception as e:
                    print(f"Napaka pri vrstici '{line}': {e}")
                    continue
                    
    # Izračun skupnih zneskov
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
            # Uporabimo obstoječi PDF parser za račun
            if doc_type == "racun":
                return _parse_racun_pdf(uploaded_file)
            else:
                return _empty_document(filename)
        else:
            return _empty_document(filename)
    except Exception as e:
        print(f"Napaka pri branju: {e}")
        return _empty_document(filename)

def _process_dataframe(df, filename):
    required_cols = ["poz", "sifra", "naziv", "kolicina", "em", "cena"]
    for col in required_cols:
        if col not in df.columns: df[col] = 0 if col in ["kolicina", "cena"] else "-"
    df["kolicina"] = pd.to_numeric(df["kolicina"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    df["cena"] = pd.to_numeric(df["cena"].astype(str).str.replace(',', '.'), errors='coerce').fillna(0)
    znesek_brez = df["cena"].sum() if "cena" in df else 0
    return {"st_dokumenta": filename, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", "znesek_brez_ddv": znesek_brez, "znesek_ddv": 0, "znesek_z_ddv": znesek_brez * 1.22, "postavke": df.to_dict("records")}

def _parse_racun_pdf(pdf_file):
    rows = []
    znesek_za_placilo = 0.0
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text: continue
            matches = re.findall(r'(?:za plačilo|znesek za plačilo)[^\d]*([\d.,]+)', text, re.IGNORECASE)
            if matches:
                raw = matches[-1].replace('.', '').replace(',', '.')
                try: znesek_za_placilo = float(raw)
                except: pass
            
            lines = text.split('\n')
            for line in lines:
                match = re.match(r'^(\d+)\s+(\d{12})\s+(.+?)\s+(\d+[.,]?\d*)\s*(?:KOS|SC)\s+(\d+[.,]?\d*)\s+(\d+[.,]?\d*)', line.strip())
                if match:
                    poz = int(match.group(1)); sifra = match.group(2); naziv = match.group(3).strip()
                    kolicina = float(match.group(5).replace(',', '.')) if match.group(5) else 1.0
                    cena = float(match.group(6).replace(',', '.')) if match.group(6) else 0.0
                    rows.append({"poz": poz, "sifra": sifra, "naziv": naziv, "kolicina": kolicina, "em": "KOS", "cena": cena})

    if znesek_za_placilo == 0 and rows: znesek_za_placilo = sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22
    return {"st_dokumenta": pdf_file.name, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]), "znesek_ddv": 0, "znesek_z_ddv": znesek_za_placilo, "postavke": rows}

def _empty_document(filename):
    return {"st_dokumenta": filename, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", "znesek_brez_ddv": 0, "znesek_ddv": 0, "znesek_z_ddv": 0, "postavke": []}
