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
        # in imajo vsaj nekaj besedila
        match = re.match(r'^(\d+)\s+(.+)$', line)
        if match:
            poz = int(match.group(1))
            rest = match.group(2)
            
            # Poiščemo vse številke v preostanku vrstice
            # (uporabimo regex, ki prepozna decimalke z vejico ali piko)
            numbers = re.findall(r'\b\d+[.,]?\d*\b', rest)
            
            # Če imamo vsaj 2 številki (količina in cena)
            if len(numbers) >= 2:
                try:
                    # Zadnja številka je ponavadi cena, predzadnja pa količina
                    cena = float(numbers[-1].replace(',', '.'))
                    kolicina = float(numbers[-2].replace(',', '.'))
                    
                    # Naziv je vse od začetka do prve številke
                    naziv = re.sub(r'\d+[.,]?\d*', '', rest).strip()
                    naziv = re.sub(r'\s+', ' ', naziv) # Počistimo presledke
                    
                    # Če je naziv prazen, damo privzeto
                    if not naziv: naziv = "Neznan artikel"
                    
                    rows.append({
                        "poz": poz,
                        "sifra": "-", # Šifre žal ne znamo izluščiti brez specifičnega formata
                        "naziv": naziv,
                        "kolicina": kolicina,
                        "em": "KOS",
                        "cena": cena
                    })
                except:
                    continue
                    
    # Če nismo našli ničesar, poskusimo še z razdelitvijo po tabulatorjih
    if not rows:
        for line in lines:
            parts = re.split(r'\t+', line.strip())
            if len(parts) >= 4 and parts[0].isdigit():
                try:
                    poz = int(parts[0])
                    # Poskusimo najti količino in ceno
                    nums = [p for p in parts if re.match(r'^\d+[.,]?\d*$', p.strip())]
                    if len(nums) >= 2:
                        rows.append({
                            "poz": poz,
                            "sifra": "-",
                            "naziv": parts[2].strip() if len(parts) > 2 else "Neznan artikel",
                            "kolicina": float(nums[0].replace(',', '.')),
                            "em": "KOS",
                            "cena": float(nums[-1].replace(',', '.'))
                        })
                except:
                    continue

    return {
        "st_dokumenta": "Ročni vnos", "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]),
        "znesek_ddv": 0, "znesek_z_ddv": sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22, 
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
