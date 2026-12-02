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
            return _process_dataframe(df, uploaded_file.name)
        elif filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(uploaded_file)
            return _process_dataframe(df, uploaded_file.name)
        elif filename.endswith('.pdf'):
            return _parse_pdf(uploaded_file, doc_type)
        else:
            return _empty_document(uploaded_file.name)
    except Exception as e:
        print(f"Napaka: {e}")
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

def _parse_pdf(pdf_file, doc_type):
    rows = []
    znesek_za_placilo = 0.0
    
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            # 1. Poskusi najti skupni znesek v besedilu
            text = page.extract_text()
            if text:
                # Iskanje vzorcev kot so "Za plačilo: 6.115,21 EUR" ali "Znesek za plačilo v EUR 6.115,21"
                matches = re.findall(r'(?:za plačilo|znesek za plačilo)[^\d]*([\d.,]+)', text, re.IGNORECASE)
                if matches:
                    # Vzemi zadnji zadetek in ga pretvori v številko
                    raw = matches[-1].replace('.', '').replace(',', '.')
                    try:
                        znesek_za_placilo = float(raw)
                    except:
                        pass
            
            # 2. Poskusi prebrati tabelo
            tables = page.extract_tables()
            for table in tables:
                for row in table:
                    # Počisti vrstico (odstrani None in odvečne presledke)
                    cleaned = [str(c).replace('\n', ' ').strip() if c else "" for c in row]
                    
                    # Preveri, ali je vrstica videti kot postavka (vsebuje vsaj 4 elemente in prvi element je številka)
                    if len(cleaned) >= 4 and cleaned[0].isdigit():
                        try:
                            poz = int(cleaned[0])
                            
                            # Logika za različne tipe dokumentov
                            if doc_type == "racun" or "račun" in pdf_file.name.lower():
                                # Za račun (eRačun.PDF) - stolpci so drugačni
                                # Poiščemo šifro, naziv, količino in ceno
                                naziv = cleaned[1] if len(cleaned) > 1 else "Neznan artikel"
                                # Količina je ponavadi v stolpcu 2 ali 3
                                kolicina_str = cleaned[2] if len(cleaned) > 2 else "1"
                                kolicina = float(kolicina_str.replace(',', '.')) if kolicina_str.replace(',', '.').replace('.', '').isdigit() else 1.0
                                
                                # Cena je ponavadi nekje na sredini/koncu
                                # Poiščemo prvo številko, ki je videti kot cena (ima decimalke)
                                cena = 0.0
                                for val in cleaned[3:]:
                                    # Preveri, če je val številka z decimalko
                                    clean_val = val.replace('.', '').replace(',', '.')
                                    try:
                                        c = float(clean_val)
                                        if c > 0:
                                            cena = c
                                            break
                                    except:
                                        continue
                                        
                                rows.append({
                                    "poz": poz,
                                    "sifra": cleaned[2] if len(cleaned) > 2 else "-",
                                    "naziv": naziv,
                                    "kolicina": kolicina,
                                    "em": "KOS",
                                    "cena": cena,
                                })
                            else:
                                # Za naročilnico in prevzemnico (Naročilnica.pdf, Prejemnica.pdf)
                                # Struktura: Poz, Naziv, Ident, Katalog, EM, Količina, Cena...
                                naziv = cleaned[1] if len(cleaned) > 1 else "Neznan artikel"
                                # Poiščemo količino in ceno v preostalih stolpcih
                                stevilke = []
                                for val in cleaned[2:]:
                                    clean_val = val.replace('.', '').replace(',', '.')
                                    try:
                                        stevilke.append(float(clean_val))
                                    except:
                                        pass
                                
                                if len(stevilke) >= 2:
                                    kolicina = stevilke[0]
                                    cena = stevilke[1]
                                elif len(stevilke) == 1:
                                    kolicina = stevilke[0]
                                    cena = 0.0
                                else:
                                    kolicina = 1.0
                                    cena = 0.0

                                rows.append({
                                    "poz": poz,
                                    "sifra": "-",
                                    "naziv": naziv,
                                    "kolicina": kolicina,
                                    "em": "KOS",
                                    "cena": cena,
                                })
                        except Exception as e:
                            continue # Preskoči vrstico, če je ne moremo pravilno prebrati

    # Če nismo našli zneska v besedilu, ga izračunamo iz postavk
    if znesek_za_placilo == 0 and rows:
        znesek_za_placilo = sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22
    elif znesek_za_placilo == 0:
        znesek_za_placilo = 0.0

    if not rows:
        # Če tabela ni bila najdena, poskusimo še z tekstovnim parserjem
        rows = _fallback_text_parser(pdf_file)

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

def _fallback_text_parser(pdf_file):
    """
    Če pdfplumber ne najde tabele, poskusimo prebrati besedilo po vrsticah.
    """
    rows = []
    with pdfplumber.open(pdf_file) as pdf:
        for page in pdf.pages:
            text = page.extract_text()
            if not text:
                continue
            lines = text.split('\n')
            for line in lines:
                line = line.strip()
                match = re.match(r'^(\d+)\s+(.*)', line)
                if match:
                    poz = match.group(1)
                    rest = match.group(2)
                    numbers = re.findall(r'\d+[.,]?\d*', rest)
                    if len(numbers) >= 2:
                        kolicina = numbers[-2]
                        cena = numbers[-1]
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
    return rows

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
