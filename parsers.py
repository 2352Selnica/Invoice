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
            return _parse_pdf_advanced(uploaded_file, doc_type)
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

def _parse_pdf_advanced(pdf_file, doc_type):
    rows = []
    znesek_za_placilo = 0.0
    raw_text_preview = "" # Za debug
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue
            
            raw_text_preview += text + "\n"
            
            # 1. Poskusi najti skupni znesek
            matches = re.findall(r'(?:za plačilo|znesek za plačilo|skupaj za plačilo)[^\d]*([\d.,]+)', text, re.IGNORECASE)
            if matches:
                raw = matches[-1].replace('.', '').replace(',', '.')
                try:
                    znesek_za_placilo = float(raw)
                except:
                    pass
            
            # 2. Poskusi prebrati tabelo
            tables = page.extract_tables()
            if tables:
                for table in tables:
                    for row in table:
                        cleaned = [str(c).replace('\n', ' ').strip() if c else "" for c in row]
                        if len(cleaned) >= 4 and cleaned[0].isdigit():
                            try:
                                poz = int(cleaned[0])
                                # Poiščemo prvo številko, ki je videti kot cena
                                cena = 0.0
                                kolicina = 1.0
                                for val in cleaned[2:]:
                                    clean_val = val.replace('.', '').replace(',', '.')
                                    try:
                                        c = float(clean_val)
                                        if c > 0:
                                            cena = c
                                            break
                                    except:
                                        continue
                                
                                naziv = cleaned[1] if len(cleaned) > 1 else "Neznan artikel"
                                rows.append({"poz": poz, "sifra": "-", "naziv": naziv, "kolicina": kolicina, "em": "KOS", "cena": cena})
                            except:
                                continue

            # 3. Če tabela ne uspe, poskusi z besedilom (vrstica po vrstica)
            if not rows:
                lines = text.split('\n')
                for line in lines:
                    # Vzorec: številka (poz), nato besedilo, nato številke
                    match = re.match(r'^(\d+)\s+(.*?)(?:\s+(\d+[.,]?\d*))?$', line.strip())
                    if match:
                        poz = int(match.group(1))
                        rest = match.group(2).strip()
                        
                        # Poišči vse številke v vrstici
                        numbers = re.findall(r'\d+[.,]?\d*', rest)
                        if numbers:
                            cena_str = numbers[-1].replace(',', '.')
                            try:
                                cena = float(cena_str)
                                # Če je cena 0, jo poskusi najti drugje
                                if cena == 0 and len(numbers) > 1:
                                     cena = float(numbers[-2].replace(',', '.'))
                                
                                # Naziv je vse pred zadnjo številko
                                naziv = re.sub(r'\d+[.,]?\d*$', '', rest).strip()
                                rows.append({"poz": poz, "sifra": "-", "naziv": naziv, "kolicina": 1.0, "em": "KOS", "cena": cena})
                            except:
                                pass

    # Če še vedno nimamo ničesar, vrni prazen
    if not rows:
        print("DEBUG: Surovo besedilo iz PDF-ja:\n", raw_text_preview[:2000])
        
    if znesek_za_placilo == 0 and rows:
        znesek_za_placilo = sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22

    return {
        "st_dokumenta": pdf_file.name,
        "datum": "-",
        "dobavitelj": "Neznan",
        "kupec": "Neznan",
        "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]),
        "znesek_ddv": 0,
        "znesek_z_ddv": znesek_za_placilo,
        "postavke": rows,
    }

def _empty_document(filename):
    return {"st_dokumenta": filename, "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan", "znesek_brez_ddv": 0, "znesek_ddv": 0, "znesek_z_ddv": 0, "postavke": []}
