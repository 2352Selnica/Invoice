import pandas as pd
import re

def parse_pasted_text(text, doc_type="racun"):
    """Razčleni besedilo, ki ga uporabnik prilepi iz Excela ali spletne tabele."""
    lines = text.strip().split('\n')
    rows = []
    
    for line in lines:
        # Razbij po tabulatorjih (Excel copy) ali več presledkih
        parts = re.split(r'\t+|\s{2,}', line.strip())
        if not parts: continue
        
        try:
            if doc_type == "narocilnica":
                # Prilepljeno iz ERP-ja: VP, Artikal, Naziv, EM, Količina, Cena, Vrednost...
                if len(parts) >= 5 and parts[0].isdigit():
                    poz = int(parts[0])
                    sifra = parts[1].strip()
                    naziv = parts[2].strip()
                    em = parts[3].strip()
                    kolicina = float(parts[4].replace('.', '').replace(',', '.'))
                    cena = float(parts[5].replace('.', '').replace(',', '.'))
                    rows.append({"poz": poz, "sifra": sifra, "naziv": naziv, "kolicina": kolicina, "em": em, "cena": cena})
            elif doc_type == "racun":
                # Prilepljeno iz PDF-ja: 1 500000766000 ŠČETKA... 20,00 15,9600
                # Ali pa iz ERP-ja: 1 123739 Krtača... KOS 800,00 0,40
                if parts[0].isdigit():
                    poz = int(parts[0])
                    sifra = parts[1].strip()
                    naziv = parts[2].strip()
                    # Poiščemo količino in ceno (vemo, da so na koncu številke)
                    stevilke = []
                    for p in reversed(parts):
                        p_clean = p.replace('.', '').replace(',', '.')
                        try:
                            stevilke.append(float(p_clean))
                        except:
                            if stevilke: break # Nehamo, ko naletimo na besedilo
                    
                    if len(stevilke) >= 2:
                        cena = stevilke[0] # Zadnja številka je ponavadi cena
                        kolicina = stevilke[-1] # Predzadnja je količina
                        rows.append({"poz": poz, "sifra": sifra, "naziv": naziv, "kolicina": kolicina, "em": "KOS", "cena": cena})
        except Exception as e:
            continue # Preskoči vrstico, če se ne ujema

    return {
        "st_dokumenta": "Ročni vnos", "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": sum([r["kolicina"] * r["cena"] for r in rows]),
        "znesek_ddv": 0, "znesek_z_ddv": sum([r["kolicina"] * r["cena"] for r in rows]) * 1.22, 
        "postavke": rows,
    }

def parse_uploaded_file(uploaded_file, doc_type="racun"):
    import pdfplumber
    filename = uploaded_file.name.lower()
    try:
        if filename.endswith('.csv'):
            df = pd.read_csv(uploaded_file)
            # ... (obstoječa logika za CSV)
        elif filename.endswith('.xlsx') or filename.endswith('.xls'):
            df = pd.read_excel(uploaded_file)
            # ... (obstoječa logika za Excel)
        elif filename.endswith('.pdf'):
            # Za račun uporabimo obstoječi PDF parser
            if doc_type == "racun":
                return _parse_racun_pdf(uploaded_file)
            else:
                return _empty_document(filename)
        else:
            return _empty_document(filename)
    except Exception as e:
        return _empty_document(filename)

# ... (pustite obstoječe funkcije _parse_racun_pdf, _parse_narocilnica_pdf, _parse_prevzemnica_pdf, _empty_document)
