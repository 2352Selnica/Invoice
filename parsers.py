def parse_pasted_text(text, doc_type="racun"):
    lines = text.strip().split('\n')
    rows = []
    
    for line in lines:
        line = line.strip()
        if not line: continue
        
        # Vrstica se začne s pozicijo (npr. "1 "), sledi kataloška, nato naziv...
        match = re.match(r'^(\d+)\s+(\d+)\s+(.+)$', line)
        if match:
            poz = int(match.group(1))
            kataloska = match.group(2) # Kataloška številka (npr. 452904)
            rest = match.group(3)
            
            # Poiščemo vse decimalke v preostanku vrstice
            decimal_numbers = re.findall(r'\b\d+[.,]\d{2}\b', rest)
            
            if len(decimal_numbers) >= 2:
                try:
                    # Poiščemo enoto (KG ali KOS)
                    em_match = re.search(r'\b(KG|KOS|SC)\b', rest, re.IGNORECASE)
                    em = em_match.group(1).upper() if em_match else "KOS"
                    
                    # Poenostavljena logika za vaš format:
                    # Če imamo več decimalk, je prva običajno količina, 
                    # zadnja pa skupna vrednost ali cena z DDV.
                    # Za potrebe tega parserja bomo vzeli:
                    # - Prvo decimalko kot količino (npr. 50,00 ali 52,00)
                    # - Predzadnjo decimalko kot ceno (npr. 3,10) - ker je zadnja ponavadi skupni znesek
                    
                    kolicina = float(decimal_numbers[0].replace(',', '.'))
                    
                    if len(decimal_numbers) >= 3:
                        cena = float(decimal_numbers[-2].replace(',', '.'))
                    else:
                        cena = float(decimal_numbers[-1].replace(',', '.'))
                    
                    # Naziv: vzamemo vse do prve decimalke ali do enote
                    naziv = re.split(r'\b(?:KG|KOS|SC)\b', rest, flags=re.IGNORECASE)[0].strip()
                    
                    rows.append({
                        "poz": poz,
                        "sifra": kataloska, 
                        "naziv": naziv,
                        "kolicina": kolicina,
                        "em": em,
                        "cena": cena
                    })
                except Exception as e:
                    print(f"Napaka pri vrstici '{line}': {e}")
                    continue
                    
    # Izračun skupnih zneskov za glavo
    skupaj_brez_ddv = sum([r["kolicina"] * r["cena"] for r in rows])
    
    return {
        "st_dokumenta": "Ročni vnos", "datum": "-", "dobavitelj": "Neznan", "kupec": "Neznan",
        "znesek_brez_ddv": skupaj_brez_ddv, "znesek_ddv": skupaj_brez_ddv * 0.22, "znesek_z_ddv": skupaj_brez_ddv * 1.22, 
        "postavke": rows,
    }
