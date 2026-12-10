import re
import pdfplumber

import re
import pdfplumber

def parse_pasted_text(text, doc_type):
    postavke = []
    st_dokumenta = "Neznano"
    
    if not text or not text.strip():
        return {"st_dokumenta": st_dokumenta, "znesek_brez_ddv": 0.0, "znesek_z_ddv": 0.0, "postavke": []}

    lines = text.split('\n')
    
    for line in lines:
        line = line.strip()
        if not line:
            continue
            
        if "460-" in line:
            match_doc = re.search(r'(\d{3}-\d+\(.*?\)/\d{4}-\d{2}-\d{2})', line)
            if match_doc:
                st_dokumenta = match_doc.group(1)
        
        # --- POSEBNO ZA PREVZEMNICO ---
        if doc_type == "prevzemnica":
            # Vzorec: Šifra (6 števk), Naziv, (neobvezno oklepaji), EM (KOS/KOM), Količina
            # Primer: "1 110587 Reseligo 3,6mg implantat nap.brizga (sc=1kos) (A) KOS 15,00 43,01"
            match = re.search(r'\b(\d{6})\s+(.+?)\s+(?:\(.*?\)\s+)?(?:\(.*?\)\s+)?\b(KOS|KOM)\b\s+([\d.,]+)', line)
            
            if match:
                sifra = match.group(1)
                naziv = re.sub(r'\(.*?\)', '', match.group(2)).strip()
                em = match.group(3) # KOS ali KOM
                
                # Količina je tukaj takoj za EM
                try: kolicina = float(match.group(4).replace('.', '').replace(',', '.'))
                except: kolicina = 0.0
                
                postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": 0.0, "em": em})

        # --- POSEBNO ZA NAROČILNICO ---
        elif doc_type == "narocilnica":
            match = re.search(r'^(?:\d+\s+)?(\d{6})\s+(.+?)\s+(?:\(.*?\)\s+)?(?:\(.*?\)\s+)?\b(KOS|KOM)\b\s*([\d.,]+)\s+([\d.,]+)', line)
            if match:
                sifra = match.group(1)
                naziv = re.sub(r'\(.*?\)', '', match.group(2)).strip()
                em = match.group(3)
                try: kolicina = float(match.group(4).replace('.', '').replace(',', '.'))
                except: kolicina = 0.0
                try: cena = float(match.group(5).replace('.', '').replace(',', '.'))
                except: cena = 0.0
                postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": cena, "em": em})

    return {"st_dokumenta": st_dokumenta, "znesek_brez_ddv": 0.0, "znesek_z_ddv": 0.0, "postavke": postavke}

def parse_uploaded_file(uploaded_file, doc_type):
    text = ""
    postavke = []
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted: text += extracted + "\n"
    except Exception:
        return {"postavke": [], "st_dokumenta": "Napaka pri branju"}

    lines = text.split('\n')
    for line in lines:
        line = line.strip()
        # Poiščemo vrstice, ki se začnejo s 6-mestno šifro (za račun)
        match = re.search(r'^(\d{6})\s+(.+?)\s+([\d.,]+)\s*(KOM|KOS)\s+([\d.,]+)\s+([\d.,]+)', line)
        if match:
            sifra = match.group(1)
            naziv = re.sub(r'\s*Blokada:.*', '', match.group(2)).strip()
            em = match.group(4)
            
            # Pravilni stolpci: Količina (3), Cena/EM (5), Vrednost (6)
            try: kolicina = float(match.group(3).replace('.', '').replace(',', '.'))
            except: kolicina = 0.0
            try: cena = float(match.group(5).replace('.', '').replace(',', '.'))
            except: cena = 0.0
            
            postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": cena, "em": em})

    return {"st_dokumenta": "Neznano", "znesek_brez_ddv": 0.0, "znesek_z_ddv": 0.0, "postavke": postavke}
        
        # --- POSEBNO ZA PREVZEMNICO ---
        if doc_type == "prevzemnica":
            # Poiščemo 6-mestno šifro
            match_sifra = re.search(r'\b(\d{6})\b', line)
            if match_sifra:
                sifra = match_sifra.group(1)
                preostanek = line[match_sifra.end():].strip()
                
                # Poiščemo VSE decimalke v preostanku
                stevilke = re.findall(r'([\d]+[.,][\d]+)', preostanek)
                
                if stevilke:
                    # Pri prevzemnici je količina običajno PRVA decimalka za šifro (npr. 5,00)
                    # ali pa predzadnja, če so še druge številke. Vzamemo prvo, ki je > 0.
                    kolicina = 0.0
                    for st_str in stevilke:
                        try:
                            val = float(st_str.replace('.', '').replace(',', '.'))
                            if val > 0:
                                kolicina = val
                                break # Vzamemo prvo najdeno vrednost in nehamo
                        except: pass
                    
                    naziv = preostanek[:preostanek.find(stevilke[0])].strip()
                    naziv = re.sub(r'\(.*?\)', '', naziv).strip()
                    
                    postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": 0.0, "em": "KOS"})

        # --- POSEBNO ZA NAROČILNICO ---
        elif doc_type == "narocilnica":
            match = re.search(r'^(?:\d+\s+)?(\d{6})\s+(.+?)\s+(?:\(.*?\)\s+)?(?:\(.*?\)\s+)?(?:KOS|KOM)?\s*([\d.,]+)\s+([\d.,]+)', line)
            if match:
                sifra = match.group(1)
                naziv = re.sub(r'\(.*?\)', '', match.group(2)).strip()
                try: kolicina = float(match.group(3).replace('.', '').replace(',', '.'))
                except: kolicina = 0.0
                try: cena = float(match.group(4).replace('.', '').replace(',', '.'))
                except: cena = 0.0
                postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": cena, "em": "KOS"})

    return {"st_dokumenta": st_dokumenta, "znesek_brez_ddv": znesek_brez_ddv, "znesek_z_ddv": znesek_z_ddv, "postavke": postavke}

def parse_uploaded_file(uploaded_file, doc_type):
    text = ""
    postavke = []
    try:
        with pdfplumber.open(uploaded_file) as pdf:
            for page in pdf.pages:
                extracted = page.extract_text()
                if extracted: text += extracted + "\n"
    except Exception as e:
        return {"postavke": [], "st_dokumenta": "Napaka pri branju"}

    lines = text.split('\n')
    for line in lines:
        line = line.strip()
        # Poiščemo vrstice, ki se začnejo s 6-mestno šifro (za račun)
        match = re.search(r'^(\d{6})\s+(.+?)\s+([\d.,]+)\s*KOM\s+([\d.,]+)\s+([\d.,]+)', line)
        if match:
            sifra = match.group(1)
            naziv = re.sub(r'\s*Blokada:.*', '', match.group(2)).strip()
            
            # Pravilni stolpci: Količina (3), Cena/EM (4), Vrednost (5)
            try: kolicina = float(match.group(3).replace('.', '').replace(',', '.'))
            except: kolicina = 0.0
            try: cena = float(match.group(4).replace('.', '').replace(',', '.'))
            except: cena = 0.0
            
            postavke.append({"sifra": sifra, "naziv": naziv, "kolicina": kolicina, "cena": cena, "em": "KOM"})

    return {"st_dokumenta": "Neznano", "znesek_brez_ddv": 0.0, "znesek_z_ddv": 0.0, "postavke": postavke}
