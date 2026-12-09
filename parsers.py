import pdfplumber
import re

def parse_uploaded_file(uploaded_file, doc_type):
    # ... vaša obstoječa logika ...
    
    if doc_type == "racun":
        # Preberemo PDF
        with pdfplumber.open(uploaded_file) as pdf:
            text = ""
            for page in pdf.pages:
                text += page.extract_text() + "\n"
        
        # S pomočjo regularnih izrazov (Regex) poiščemo vrstice s podatki
        postavke = []
        # Primer Regexa za vrstico: "110073 BRETARIS Genuai... 1.000000 19.600000"
        # Prilagoditi ga morate točno vašemu formatu računa!
        pattern = r"(\d{6})\s+(.+?)\s+(\d+\.\d+)\s+(\d+\.\d+)"
        
        for line in text.split('\n'):
            match = re.search(pattern, line)
            if match:
                sifra = match.group(1)
                naziv = match.group(2).strip()
                kolicina = float(match.group(3))
                cena = float(match.group(4))
                
                postavke.append({
                    "sifra": sifra,
                    "naziv": naziv,
                    "kolicina": kolicina,
                    "cena": cena
                })
        
        return {"postavke": postavke, "st_dokumenta": "..."} # Dodajte še ostale podatke
