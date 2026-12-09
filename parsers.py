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
        
        # Iskanje postavk - univerzalni vzorec
        # Poišče 6-mestno šifro, nato poljuben naziv, nato dve decimalki (količina, cena)
        # Ta vzorec ignorira morebitne oznake (KOS, (A), sc=1kos) pred ali za šifro.
        match = re.search(r'(\d{6})\s+(.+?)\s+(?:\(.*?\)\s+)?(?:\(.*?\)\s+)?(?:KOS|KOM)?\s*([\d.,]+)\s+([\d.,]+)', line)
        
        if match:
            sifra = match.group(1)
            naziv = match.group(2).strip()
            
            # Počistimo naziv (odstranimo oklepaje in oznake)
            naziv = re.sub(r'\(.*?\)', '', naziv).strip()
            naziv = re.sub(r'sc=\d+kos', '', naziv, flags=re.IGNORECASE).strip()
            
            try:
                kolicina = float(match.group(3).replace('.', '').replace(',', '.'))
            except:
                kolicina = 0.0
                
            try:
                cena = float(match.group(4).replace('.', '').replace(',', '.'))
            except:
                cena = 0.0
            
            # Preverimo, ali je to res postavka (količina in cena morata biti večji od 0)
            if kolicina > 0 or cena > 0:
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
