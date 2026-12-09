import re
import pdfplumber

def parse_pasted_text(text, doc_type):
    """
    Razčleni prilepljeno besedilo in vrne slovar s podatki o dokumentu.
    """
    postavke = []
    st_dokumenta = "Neznano"
    znesek_brez_ddv = 0.0
    znesek_z_ddv = 0.0
    
    if not text or not text.strip():
        return {
            "st_dokumenta": st_dokumenta,
            "znesek_brez_ddv": znesek_brez_ddv,
            "znesek_z_ddv": znesek_z_ddv,
            "postavke": postavke
        }

    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        # 1. Poskusimo najti številko dokumenta (npr. "460-1(809005)/2026-24-01")
        if "460-" in line or "Račun št" in line or "Naročilnica" in line:
            # Preprost regex za iskanje številke dokumenta
            match_doc = re.search(r'(\d{3}-\d+\(.*?\)/\d{4}-\d{2}-\d{2})', line)
            if match_doc:
                st_dokumenta = match_doc.group(1)
        
        # 2. Poskusimo najti postavke (Kataloška, Naziv, Količina, Cena)
        # Vzorec: 6 števk (šifra), sledi besedilo, nato decimalke za količino in ceno
        # Primer: "1 283886 Cerson 5mg tbl a30 SC 40,00 3,54"
        match_item = re.search(r'(?:\d+\s+)?(\d{6})\s+(.+?)\s+([\d.,]+)\s+([\d.,]+)$', line)
        
        if match_item:
            sifra = match_item.group(1)
            naziv = match_item.group(2).strip()
            
            # Pretvorba količine in cene (zamenjamo vejice s pikami za float)
            try:
                kolicina_str = match_item.group(3).replace('.', '').replace(',', '.')
                kolicina = float(kolicina_str)
            except ValueError:
                kolicina = 0.0
                
            try:
                cena_str = match_item.group(4).replace('.', '').replace(',', '.')
                cena = float(cena_str)
            except ValueError:
                cena = 0.0
            
            postavke.append({
                "sifra": sifra,
                "naziv": naziv,
                "kolicina": kolicina,
                "cena": cena,
                "em": "KOS" # Privzeta enota
            })
            
    # 3. Poskusimo najti skupne zneske (za potrebe kartic na vrhu)
    # Poiščemo vrstice, ki se začnejo z "Skupaj" ali "Za plačilo"
    for line in lines:
        if "Skupaj brez DDV" in line or "Osnova za DDV" in line:
            match_sum = re.search(r'([\d.,]+)', line)
            if match_sum:
                try:
                    znesek_brez_ddv = float(match_sum.group(1).replace('.', '').replace(',', '.'))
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
    """
    Prebere PDF datoteko in vrne slovar s podatki.
    (To funkcijo verjetno že imate, a tukaj je osnutek za vsak slučaj)
    """
    text = ""
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted:
                    text += extracted + "\n"
    except Exception as e:
        print(f"Napaka pri branju PDF: {e}")
        return {"postavke": [], "st_dokumenta": "Napaka pri branju"}

    # Ker imamo sedaj besedilo iz PDF-ja, lahko uporabimo kar isto logiko kot zgoraj
    # (predpostavimo, da je format besedila enak kot pri kopiranju)
    return parse_pasted_text(text, doc_type)
