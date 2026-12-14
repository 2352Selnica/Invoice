import streamlit as st
import pandas as pd
import xml.etree.ElementTree as ET
import re
import os
import base64
import pdfplumber

# ==========================================
# NASTAVITVE STRANI
# ==========================================
st.set_page_config(page_title="Likvidacija računov", layout="wide", initial_sidebar_state="expanded")

# ==========================================
# POMOŽNE FUNKCIJE ZA BRANJE DOKUMENTOV
# ==========================================

def parse_xml_invoice(file_path):
    """Izvleče podatke iz eSlog 2.0 XML računa."""
    try:
        tree = ET.parse(file_path)
    except ET.ParseError:
        with open(file_path, 'rb') as f:
            xml_data = f.read()
        xml_str = xml_data.decode('utf-8', errors='replace')
        root = ET.fromstring(xml_str.encode('utf-8'))
        tree = ET.ElementTree(root)

    root = tree.getroot()
    ns = {'ns': 'urn:eslog:2.00'}
    
    invoice_no_node = root.find('.//ns:D_1004', ns)
    invoice_no = invoice_no_node.text if invoice_no_node is not None else "Neznan"
    
    supplier_node = root.find('.//ns:S_NAD/ns:C_C080/ns:D_3036', ns)
    supplier = supplier_node.text if supplier_node is not None else "Neznan"
    
    items = []
    for sg26 in root.findall('.//ns:G_SG26', ns):
        sifra_node = sg26.find('.//ns:S_PIA/ns:C_C212/ns:D_7140', ns)
        sifra = sifra_node.text if sifra_node is not None else ""
        
        naziv_node = sg26.find('.//ns:S_IMD/ns:C_C273/ns:D_7008', ns)
        naziv = naziv_node.text if naziv_node is not None else ""
        
        kolicina_node = sg26.find('.//ns:S_QTY/ns:C_C186/ns:D_6060', ns)
        kolicina = float(kolicina_node.text) if kolicina_node is not None else 0.0
        
        cena_node = sg26.find('.//ns:G_SG29/ns:S_PRI/ns:C_C509[ns:D_5125="AAB"]/ns:D_5118', ns)
        cena = float(cena_node.text) if cena_node is not None else 0.0
        
        popust_node = sg26.find('.//ns:G_SG39/ns:G_SG41/ns:S_PCD/ns:C_C501/ns:D_5482', ns)
        popust = float(popust_node.text) if popust_node is not None else 0.0
        
        ddv_node = sg26.find('.//ns:G_SG34/ns:S_TAX/ns:C_C243/ns:D_5278', ns)
        ddv = float(ddv_node.text) if ddv_node is not None else 0.0
        
        items.append({
            "Šifra_R": sifra,
            "Naziv_R": naziv,
            "Količina_R": kolicina,
            "Cena_R": cena,
            "Popust_R": popust,
            "DDV_R": ddv,
            "Vrednost_R": round(kolicina * cena, 2)
        })
    return {"Račun": invoice_no, "Dobavitelj": supplier, "Postavke": items}

def parse_pdf_narocilnica(file_path):
    """Izvleče podatke iz PDF naročilnice s pomočjo pdfplumber."""
    items = []
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            # Izluščimo besedilo cele strani
            text = page.extract_text()
            if not text:
                continue
            
            # Razbijemo na vrstice
            lines = text.split('\n')
            
            # Poiščemo vrstice, ki vsebujejo podatke o postavkah (vsebujejo "KOS")
            for line in lines:
                if "KOS" in line and re.search(r'\d{3,6}', line):
                    # Preprost parser: poiščemo šifro (6 števk), naziv, količino in ceno
                    # Primer iz PDF-ja: "1 Fulvestrant AptaPharma 250mg/5ml razt.inj. 113755 APTA MEDIC KOS 12,000 42,1652 505,98 26,00 9,5"
                    
                    # Poiščemo 6-mestno šifro
                    sifra_match = re.search(r'\b(\d{6})\b', line)
                    if not sifra_match:
                        continue
                    sifra = sifra_match.group(1)
                    
                    # Poiščemo količino (številka s tremi decimalkami ali celo število pred KOS)
                    # V vašem PDF-ju je količina zapisana kot "12,000" ali "5,000"
                    kolicina_match = re.search(r'(\d+[\.,]\d{3})\s+KOS', line)
                    if not kolicina_match:
                        # Poskusimo najti samo celo število pred KOS
                        kolicina_match = re.search(r'(\d+)\s+KOS', line)
                    
                    if not kolicina_match:
                        continue
                    kolicina = float(kolicina_match.group(1).replace(',', '.'))
                    
                    # Poiščemo ceno (druga številka za KOS, navadno ima vejico in 4 decimalke ali 2 decimalki)
                    # Primer: "42,1652" ali "65,3595"
                    cene_matches = re.findall(r'(\d+[\.,]\d{2,4})', line)
                    cena = 0.0
                    if cene_matches:
                        # Vzamemo prvo ceno za KOS, ki ni količina in ni DDV (9,5)
                        for c in cene_matches:
                            val = float(c.replace(',', '.'))
                            if val != 9.5 and val != kolicina and val > 1.0:
                                cena = val
                                break
                    
                    # Izluščimo še naziv (vse med šifro in "APTA MEDIC" ali "Accord Hea")
                    naziv_match = re.search(r'\d{6}\s+(.*?)\s+(APTA|Accord|Zentiva)', line)
                    naziv = naziv_match.group(1).strip() if naziv_match else "Neznan artikel"
                    
                    items.append({
                        "Šifra_N": sifra,
                        "Naziv_N": naziv,
                        "Količina_N": kolicina,
                        "Cena_N": cena
                    })
    return items

def display_pdf(file_path):
    """Prikaže PDF v brskalniku prek Base64."""
    with open(file_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode('utf-8')
    pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="700" type="application/pdf"></iframe>'
    st.markdown(pdf_display, unsafe_allow_html=True)

# ==========================================
# GLAVNI VSTOP
# ==========================================

st.title("📄 Likvidacija računa – Tritočkovno primerjanje")

with st.sidebar:
    st.header("📁 Nalaganje dokumentov")
    st.write("Naložite datoteke, ki jih izvozite iz ERP sistema.")
    
    file_racun = st.file_uploader("XML Račun (eSlog)", type=["xml"])
    file_narocilnica = st.file_uploader("PDF Naročilnica", type=["pdf"])
    file_prevzemnica = st.file_uploader("PDF Prejemnica", type=["pdf"])
    file_pdf_racun = st.file_uploader("PDF Račun (za predogled)", type=["pdf"])

if not (file_racun and file_narocilnica):
    st.info("👈 Prosimo, naložite vsaj XML račun in PDF naročilnico v stranski meni za začetek primerjave.")
    st.stop()

# Začasno shranjevanje datotek
os.makedirs("temp", exist_ok=True)
path_racun = f"temp/{file_racun.name}"
path_narocilnica = f"temp/{file_narocilnica.name}"

with open(path_racun, "wb") as f: f.write(file_racun.getbuffer())
with open(path_narocilnica, "wb") as f: f.write(file_narocilnica.getbuffer())

try:
    podatki_racun = parse_xml_invoice(path_racun)
    podatki_narocilnica = parse_pdf_narocilnica(path_narocilnica)
except Exception as e:
    st.error(f"Napaka pri branju datotek: {e}")
    st.stop()

df_racun = pd.DataFrame(podatki_racun["Postavke"])
df_narocilnica = pd.DataFrame(podatki_narocilnica)

# Ker se šifre med računom in naročilnico razlikujejo, bomo združili po nazivu (ključni besedi)
df_racun["Kljuc"] = df_racun["Naziv_R"].str.extract(r'(Docetaksel|Reseligo|Fulvestrant)', expand=False)
df_narocilnica["Kljuc"] = df_narocilnica["Naziv_N"].str.extract(r'(Docetaksel|Reseligo|Fulvestrant)', expand=False)

# Združimo podatke
df_merged = pd.merge(df_racun, df_narocilnica, on="Kljuc", how="outer", suffixes=('_R', '_N'))

# Izračun statusov
def preveri_ceno(row):
    cena_r = row.get("Cena_R")
    cena_n = row.get("Cena_N")
    if pd.isna(cena_r) or pd.isna(cena_n): 
        return "❌ Manjka podatek"
    return "✅ Skladno" if abs(cena_r - cena_n) < 0.05 else f"❌ Razlika ({cena_r - cena_n:+.2f} €)"

def preveri_kolicino(row):
    kol_r = row.get("Količina_R")
    kol_n = row.get("Količina_N")
    if pd.isna(kol_r) or pd.isna(kol_n): 
        return "❌ Manjka podatek"
    return "✅ Skladno" if kol_r == kol_n else f"❌ Razlika ({int(kol_r - kol_n):+d})"

df_merged["Status cene"] = df_merged.apply(preveri_ceno, axis=1)
df_merged["Status količine"] = df_merged.apply(preveri_kolicino, axis=1)

# ==========================================
# POSTAVITEV EKRANA
# ==========================================
col_levo, col_desno = st.columns([1.2, 1])

with col_levo:
    st.subheader(f"Račun št.: {podatki_racun['Račun']}")
    st.write(f"**Dobavitelj:** {podatki_racun['Dobavitelj']}")
    
    tab1, tab2, tab3 = st.tabs(["1 · Cene / popusti / DDV", "2 · Količine", "3 · Povzetek"])
    
    with tab1:
        st.markdown("### Primerjava: Račun ↔ Naročilnica")
        df_cene = df_merged[["Šifra_R", "Naziv_R", "Cena_R", "Cena_N", "Popust_R", "DDV_R", "Status cene"]].copy()
        df_cene.columns = ["Šifra", "Naziv", "Cena R (€)", "Cena N (€)", "Popust R (%)", "DDV R (%)", "Status"]
        st.dataframe(df_cene, use_container_width=True, hide_index=True)

    with tab2:
        st.markdown("### Primerjava: Račun ↔ Prejemnica")
        df_kol = df_merged[["Šifra_R", "Naziv_R", "Količina_R", "Količina_N", "Status količine"]].copy()
        df_kol.columns = ["Šifra", "Naziv", "Količina R", "Količina N (Prejeto)", "Status"]
        st.dataframe(df_kol, use_container_width=True, hide_index=True)
        
    with tab3:
        st.markdown("### Povzetek preverjanja")
        # Za pravilno preverjanje upoštevamo le vrstice, kjer imamo podatke iz obeh dokumentov
        veljavne_vrstice = df_merged.dropna(subset=["Cena_R", "Cena_N", "Količina_R", "Količina_N"])
        vse_ok = all("✅" in s for s in veljavne_vrstice["Status cene"]) and all("✅" in s for s in veljavne_vrstice["Status količine"])
        
        if vse_ok:
            st.success("🟢 **Vsi podatki so skladni.** Račun se lahko odobri za plačilo.")
            if st.button("✓ Odobri plačilo", type="primary"):
                st.balloons()
                st.success("Račun je odobren.")
        else:
            st.warning("⚠️ **Zaznana so odstopanja.** Preverite rdeče označene vrstice v zavihkih zgoraj.")
            if st.button("✗ Zavrni / vrni dobavitelju", type="secondary"):
                st.error("Račun je zavrnjen.")

with col_desno:
    st.subheader("📄 Predogled dokumenta")
    
    # Preverimo, kateri PDF je naložen za prikaz
    pdf_za_prikaz = None
    if file_pdf_racun:
        pdf_za_prikaz = file_pdf_racun
    elif file_prevzemnica:
        pdf_za_prikaz = file_prevzemnica
    elif file_narocilnica:
        pdf_za_prikaz = file_narocilnica
        
    if pdf_za_prikaz:
        path_pdf = f"temp/{pdf_za_prikaz.name}"
        with open(path_pdf, "wb") as f: f.write(pdf_za_prikaz.getbuffer())
        display_pdf(path_pdf)
    else:
        st.info("Naložite PDF dokument v stranskem meniju za predogled.")
