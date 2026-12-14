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
# POMOŽNE FUNKCIJE
# ==========================================

def varen_float(vrednost, privzeto=0.0):
    """Varno pretvori poljuben niz v float (odstrani €, %, presledke, zamenja vejico s piko)."""
    if vrednost is None:
        return privzeto
    if isinstance(vrednost, (int, float)):
        return float(vrednost)
    s = str(vrednost).strip()
    if not s:
        return privzeto
    # Odstranimo morebitne oznake valut in odstotkov
    s = s.replace("€", "").replace("%", "").replace(" ", "").strip()
    # Zamenjamo decimalno vejico s piko (pazimo na tisočice, če so prisotne)
    if "," in s and "." in s:
        # npr. 1.234,56 -> 1234.56
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return privzeto

def izloci_kljuc(naziv):
    """Iz naziva izlušči enoličen ključ za parjenje (tip + jakost)."""
    if not naziv:
        return ""
    s = str(naziv).lower()
    if "docetaksel" in s:
        m = re.search(r'(\d+)\s*mg', s)
        return f"docetaksel_{m.group(1)}" if m else "docetaksel"
    if "reseligo" in s:
        return "reseligo_3.6"
    if "fulvestrant" in s:
        return "fulvestrant_250"
    return s.split()[0] if s.split() else ""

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
    
    order_ref = ""
    for rff in root.findall('.//ns:G_SG1/ns:S_RFF/ns:C_C506', ns):
        d1153 = rff.find('ns:D_1153', ns)
        if d1153 is not None and d1153.text == 'ON':
            d1154 = rff.find('ns:D_1154', ns)
            if d1154 is not None:
                order_ref = d1154.text

    items = []
    for sg26 in root.findall('.//ns:G_SG26', ns):
        sifra_node = sg26.find('.//ns:S_PIA/ns:C_C212/ns:D_7140', ns)
        sifra = sifra_node.text if sifra_node is not None else ""
        
        naziv_node = sg26.find('.//ns:S_IMD/ns:C_C273/ns:D_7008', ns)
        naziv = naziv_node.text if naziv_node is not None else ""
        
        kolicina_node = sg26.find('.//ns:S_QTY/ns:C_C186/ns:D_6060', ns)
        kolicina = varen_float(kolicina_node.text if kolicina_node is not None else "0")
        
        cena_node = sg26.find('.//ns:G_SG29/ns:S_PRI/ns:C_C509[ns:D_5125="AAB"]/ns:D_5118', ns)
        cena = varen_float(cena_node.text if cena_node is not None else "0")
        
        popust_node = sg26.find('.//ns:G_SG39/ns:G_SG41/ns:S_PCD/ns:C_C501/ns:D_5482', ns)
        popust = varen_float(popust_node.text if popust_node is not None else "0")
        
        ddv_node = sg26.find('.//ns:G_SG34/ns:S_TAX/ns:C_C243/ns:D_5278', ns)
        ddv = varen_float(ddv_node.text if ddv_node is not None else "0")
        
        items.append({
            "Šifra": sifra,
            "Naziv": naziv,
            "Količina_R": kolicina,
            "Cena_R": cena,
            "Popust_R": popust,
            "DDV_R": ddv,
            "Kljuc": izloci_kljuc(naziv)
        })
    return {"Račun": invoice_no, "Dobavitelj": supplier, "Naročilo": order_ref, "Postavke": items}

def parse_pdf_narocilnica(file_path):
    """Izvleče podatke iz PDF naročilnice s pomočjo pdfplumber (tabele + besedilo)."""
    items = []
    narocilo_st = ""
    polno_besedilo = ""

    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            besedilo = page.extract_text() or ""
            polno_besedilo += besedilo + "\n"

            # Poskusimo izluščiti tabele
            tabele = page.extract_tables()
            for tabela in tabele:
                for vrstica in tabela:
                    if not vrstica:
                        continue
                    # Združimo celice v en niz
                    niz = " ".join([str(c) for c in vrstica if c is not None])
                    if "KOS" in niz and re.search(r'\d{6}', niz):
                        # Izluščimo podatke iz celic
                        # Poiščemo šifro (6 števk, lahko v katerikoli celici)
                        sifra = ""
                        for c in vrstica:
                            if c and re.fullmatch(r'\d{6}', str(c).strip()):
                                sifra = str(c).strip()
                                break
                        if not sifra:
                            m = re.search(r'\b(\d{6})\b', niz)
                            if m:
                                sifra = m.group(1)

                        # Količina: številka pred KOS
                        kolicina = 0.0
                        m_kol = re.search(r'([\d\.,]+)\s*KOS', niz)
                        if m_kol:
                            kolicina = varen_float(m_kol.group(1))

                        # Cena: poiščemo v celicah za KOS
                        cena = 0.0
                        # Pregledamo celice desno od KOS
                        kos_indeks = None
                        for i, c in enumerate(vrstica):
                            if c and "KOS" in str(c).upper():
                                kos_indeks = i
                                break
                        if kos_indeks is not None:
                            for c in vrstica[kos_indeks+1:]:
                                if c:
                                    val = varen_float(c)
                                    if val > 0 and abs(val - 9.5) > 0.01:
                                        cena = val
                                        break

                        # Naziv: vzamemo celico, ki ni šifra, ni KOS, ni številka
                        naziv = ""
                        for c in vrstica:
                            if not c:
                                continue
                            cs = str(c).strip()
                            if cs == sifra or "KOS" in cs.upper():
                                continue
                            if re.fullmatch(r'[\d\.,]+', cs):
                                continue
                            if len(cs) > 4:
                                naziv = cs
                                break

                        if sifra:
                            items.append({
                                "Šifra_N": sifra,
                                "Naziv_N": naziv,
                                "Količina_N": kolicina,
                                "Cena_N": cena,
                                "Kljuc": izloci_kljuc(naziv)
                            })

    # Če tabele niso vrnile ničesar, poskusimo še z besedilom
    if not items:
        for line in polno_besedilo.split('\n'):
            if "KOS" not in line:
                continue
            m_id = re.search(r'\b(\d{6})\b', line)
            if not m_id:
                continue
            sifra = m_id.group(1)
            m_kol = re.search(r'([\d\.,]+)\s*KOS', line)
            if not m_kol:
                continue
            kolicina = varen_float(m_kol.group(1))

            # Cena: prva številka za KOS, ki ni 9.5
            po_kos = line.split("KOS", 1)[1]
            stevilke = re.findall(r'(\d+(?:[\.,]\d+)?)', po_kos)
            cena = 0.0
            for num in stevilke:
                val = varen_float(num)
                if val > 0 and abs(val - 9.5) > 0.01:
                    cena = val
                    break

            # Naziv: izluščimo iz vrstice
            pred_kos = line.split("KOS", 1)[0]
            naziv_raw = re.sub(r'^\s*\d+\s+', '', pred_kos)
            naziv_raw = re.sub(r'\b' + re.escape(sifra) + r'\b', '', naziv_raw)
            naziv_raw = re.sub(r'\s+[A-ZČŠŽ][A-ZČŠŽ\s]+$', '', naziv_raw).strip()

            items.append({
                "Šifra_N": sifra,
                "Naziv_N": naziv_raw,
                "Količina_N": kolicina,
                "Cena_N": cena,
                "Kljuc": izloci_kljuc(naziv_raw)
            })

    # Poiščemo številko naročila v celotnem besedilu
    m = re.search(r'NAROČILO\s+št\.?\s*:?\s*([A-Z0-9\-/]+)', polno_besedilo)
    if m:
        narocilo_st = m.group(1)

    return {"Naročilo": narocilo_st, "Postavke": items}

def display_pdf(file_path):
    """Prikaže PDF v brskalniku prek Base64."""
    with open(file_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode('utf-8')
    pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="750" type="application/pdf"></iframe>'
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

os.makedirs("temp", exist_ok=True)
path_racun = f"temp/{file_racun.name}"
path_narocilnica = f"temp/{file_narocilnica.name}"

with open(path_racun, "wb") as f:
    f.write(file_racun.getbuffer())
with open(path_narocilnica, "wb") as f:
    f.write(file_narocilnica.getbuffer())

try:
    podatki_racun = parse_xml_invoice(path_racun)
    podatki_narocilnica = parse_pdf_narocilnica(path_narocilnica)
except Exception as e:
    st.error(f"Napaka pri branju datotek: {e}")
    st.stop()

df_racun = pd.DataFrame(podatki_racun["Postavke"])
df_narocilnica = pd.DataFrame(podatki_narocilnica["Postavke"])

if df_racun.empty:
    st.error("XML račun ne vsebuje postavk.")
    st.stop()
if df_narocilnica.empty:
    st.error("PDF naročilnica ne vsebuje prepoznanih postavk (KOS). Preverite, ali je PDF skeniran (slika) ali vsebuje besedilo.")
    st.stop()

# Združimo po Kljuc
df_merged = pd.merge(
    df_racun,
    df_narocilnica,
    on="Kljuc",
    how="outer",
    suffixes=("_R", "_N")
)

# Poskrbimo, da stolpca Naziv_R in Naziv_N vedno obstajata
if "Naziv_R" not in df_merged.columns:
    df_merged["Naziv_R"] = ""
if "Naziv_N" not in df_merged.columns:
    df_merged["Naziv_N"] = ""
df_merged["Naziv_R"] = df_merged["Naziv_R"].fillna(df_merged["Naziv_N"])
df_merged["Naziv_N"] = df_merged["Naziv_N"].fillna(df_merged["Naziv_R"])

def preveri_ceno(row):
    cena_r = row.get("Cena_R")
    cena_n = row.get("Cena_N")
    if pd.isna(cena_r) or pd.isna(cena_n):
        return "❌ Manjka podatek"
    return "✅ Skladno" if abs(cena_r - cena_n) < 0.05 else f"❌ Razlika ({cena_r - cena_n:+.4f} €)"

def preveri_kolicino(row):
    kol_r = row.get("Količina_R")
    kol_n = row.get("Količina_N")
    if pd.isna(kol_r) or pd.isna(kol_n):
        return "❌ Manjka podatek"
    return "✅ Skladno" if abs(kol_r - kol_n) < 0.001 else f"❌ Razlika ({kol_r - kol_n:+.2f})"

df_merged["Status cene"] = df_merged.apply(preveri_ceno, axis=1)
df_merged["Status količine"] = df_merged.apply(preveri_kolicino, axis=1)

# ==========================================
# POSTAVITEV EKRANA
# ==========================================
col_levo, col_desno = st.columns([1.2, 1])

with col_levo:
    st.subheader(f"Račun št.: {podatki_racun['Račun']}")
    st.write(f"**Dobavitelj:** {podatki_racun['Dobavitelj']}")
    if podatki_racun.get("Naročilo"):
        st.write(f"**Naročilo kupca:** {podatki_racun['Naročilo']}")
    if podatki_narocilnica.get("Naročilo"):
        st.write(f"**Naročilnica (PDF):** {podatki_narocilnica['Naročilo']}")

    tab1, tab2, tab3 = st.tabs(["1 · Cene / popusti / DDV", "2 · Količine", "3 · Povzetek"])

    with tab1:
        st.markdown("### Primerjava: Račun ↔ Naročilnica")
        df_cene = pd.DataFrame({
            "Šifra R": df_merged.get("Šifra", ""),
            "Šifra N": df_merged.get("Šifra_N", ""),
            "Naziv": df_merged["Naziv_R"],
            "Cena R (€)": df_merged.get("Cena_R"),
            "Cena N (€)": df_merged.get("Cena_N"),
            "Popust R (%)": df_merged.get("Popust_R"),
            "DDV R (%)": df_merged.get("DDV_R"),
            "Status": df_merged["Status cene"],
        })
        st.dataframe(df_cene, use_container_width=True, hide_index=True)

    with tab2:
        st.markdown("### Primerjava: Račun ↔ Naročilnica (količine)")
        df_kol = pd.DataFrame({
            "Šifra R": df_merged.get("Šifra", ""),
            "Šifra N": df_merged.get("Šifra_N", ""),
            "Naziv": df_merged["Naziv_R"],
            "Količina R": df_merged.get("Količina_R"),
            "Količina N": df_merged.get("Količina_N"),
            "Status": df_merged["Status količine"],
        })
        st.dataframe(df_kol, use_container_width=True, hide_index=True)

    with tab3:
        st.markdown("### Povzetek preverjanja")
        vse_cene_ok = all("✅" in s for s in df_merged["Status cene"])
        vse_kol_ok = all("✅" in s for s in df_merged["Status količine"])
        vse_ok = vse_cene_ok and vse_kol_ok

        st.write(f"**Cene:** {'🟢 Skladno' if vse_cene_ok else '🔴 Odstopanja'}")
        st.write(f"**Količine:** {'🟢 Skladno' if vse_kol_ok else '🔴 Odstopanja'}")

        if vse_ok:
            st.success("🟢 **Vsi podatki so skladni.** Račun se lahko odobri za plačilo.")
            if st.button("✓ Odobri plačilo", type="primary"):
                st.balloons()
                st.success("Račun je odobren.")
        else:
            st.warning("⚠️ **Zaznana so odstopanja.** Preverite rdeče označene vrstice.")
            if st.button("✗ Zavrni / vrni dobavitelju", type="secondary"):
                st.error("Račun je zavrnjen.")

with col_desno:
    st.subheader("📄 Predogled dokumenta")
    pdf_moznosti = {}
    if file_pdf_racun:
        pdf_moznosti["PDF Račun"] = file_pdf_racun
    if file_narocilnica:
        pdf_moznosti["PDF Naročilnica"] = file_narocilnica
    if file_prevzemnica:
        pdf_moznosti["PDF Prejemnica"] = file_prevzemnica

    if pdf_moznosti:
        izbira = st.radio("Izberi dokument za predogled:", list(pdf_moznosti.keys()), horizontal=True)
        izbran_file = pdf_moznosti[izbira]
        path_pdf = f"temp/{izbran_file.name}"
        with open(path_pdf, "wb") as f:
            f.write(izbran_file.getbuffer())
        display_pdf(path_pdf)
    else:
        st.info("Naložite PDF dokument v stranskem meniju za predogled.")
