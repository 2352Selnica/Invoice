import re
import pdfplumber

def parse_pasted_text(text, doc_type):
    postavke = []
    st_dokumenta = "Neznano"
    znesek_brez_ddv = 0.0
    znesek_z_ddv = 0.0
    
    if not text or not text.strip():
        return {"st_dokumenta": st_dokumenta, "znesek_brez_ddv": 0.0, "znesek_z_ddv": 0.0, "postavke": []}

    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # Iskanje številke dokumenta
        if "460-" in line:
            match_doc = re.search(r'(\d{3}-\d+\(.*?\)/\d{4}-\d{2}-\d{2})', line)
            if match_doc:
                st_dokumenta = match_doc.group(1)
        
        # --- PAMETNEJŠE ISKANJE POSTAVK ---
        # 1. Poiščemo 6-mestno šifro (npr. 113755 ali 147039)
        match_sifra = re.search(r'\b(\d{6})\b', line)
        
        if match_sifra:
            sifra = match_sifra.group(1)
            
            # Vzamemo preostanek vrstice za šifro
            preostanek = line[match_sifra.end():].strip()
            
            # Iz preostanka poberemo samo decimalke (količina in cena sta običajno na koncu)
            # Poiščemo vsa števila, ki imajo decimalko (npr. 12,00 ali 42,17 ali 12.00)
            stevilke = re.findall(r'([\d]+[.,][\d]+)', preostanek)
            
            if len(stevilke) >= 2:
                # Zadnji dve števili z decimalko sta običajno količina in cena
                # (V računih je včasih vmes še DDV stopnja, zato vzamemo zadnji dve)
                kolicina_str = stevilke[-2]
                cena_str = stevilke[-1]
                
                # Počistimo naziv (vzamemo vse od začetka preostanka do prve najdene številke)
                prva_stevilka_idx = preostanek.find(kolicina_str)
                naziv = preostanek[:prva_stevilka_idx].strip()
                
                # Odstranimo odvečne oznake iz naziva (oklepaje, KOS itd.)
                naziv = re.sub(r'\(.*?\)', '', naziv) # briše oklepaje
                naziv = re.sub(r'\bKOS\b|\bKOM\b', '', naziv) # briše KOS/KOM
                naziv = naziv.strip(' -,')
                
                try:
                    kolicina = float(kolicina_str.replace('.', '').replace(',', '.'))
                except:
                    kolicina = 0.0
                    
                try:
                    cena = float(cena_str.replace('.', '').replace(',', '.'))
                except:
                    cena = 0.0
                
                postavke.append({
                    "sifra": sifra,
                    "naziv": naziv,
                    "kolicina": kolicina,
                    "cena": cena,
                    "em": "KOS"
                })

    # Iskanje skupnih zneskov
    for line in lines:
        if "Skupaj brez DDV" in line or "Osnova za DDV" in line:
            match_sum = re.search(r'([\d.,]+)', line)
            if match_sum:
                try:
                    val = float(match_sum.group(1).replace('.', '').replace(',', '.'))
                    if val > znesek_brez_ddv: znesek_brez_ddv = val
                except: pass
        if "Skupaj za plačilo" in line or "Skupaj z DDV" in line:
            match_sum = re.search(r'([\d.,]+)', line)
            if match_sum:
                try:
                    znesek_z_ddv = float(match_sum.group(1).replace('.', '').replace(',', '.'))
                except: pass

    return {
        "st_dokumenta": st_dokumenta,
        "znesek_brez_ddv": znesek_brez_ddv,
        "znesek_z_ddv": znesek_z_ddv,
        "postavke": postavke
    }

def parse_uploaded_file(uploaded_file, doc_type):
    text = ""
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted: text += extracted + "\n"
    except Exception as e:
        print(f"Napaka pri branju PDF: {e}")
        return {"postavke": [], "st_dokumenta": "Napaka pri branju"}

    return parse_pasted_text(text, doc_type)
