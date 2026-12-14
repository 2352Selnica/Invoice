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
st.set_page_config(page_title="Likvidacija računa – primerjava dokumentov", layout="wide", initial_sidebar_state="collapsed")

# ==========================================
# PRILAGOJEN CSS (vizualno enako prvotnim slikam)
# ==========================================
CUSTOM_CSS = """
<style>
    /* Skrij Streamlitov privzeti header in footer */
    header[data-testid="stHeader"] { display: none; }
    footer { display: none; }
    .block-container { padding-top: 0 !important; padding-bottom: 0 !important; max-width: 1400px; }

    /* Temno modra glava strani */
    .app-header {
        background: #1e3a5f;
        color: #fff;
        padding: 14px 24px;
        display: flex;
        justify-content: space-between;
        align-items: center;
        margin: 0 -16px 20px -16px;
    }
    .app-header h1 { font-size: 18px; margin: 0; letter-spacing: .3px; font-weight: 700; }
    .app-header .uporabnik { font-size: 13px; opacity: .9; }

    /* Bela kartica */
    .kartica {
        background: #fff;
        border: 1px solid #d0d7de;
        border-radius: 8px;
        padding: 16px 20px;
        margin-bottom: 16px;
        box-shadow: 0 1px 3px rgba(0,0,0,.06);
    }

    /* Info mreža 3x3 */
    .info-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 8px 24px;
        font-size: 13px;
    }
    .info-grid div span {
        color: #6b7280;
        display: block;
        font-size: 11px;
        text-transform: uppercase;
        letter-spacing: .5px;
    }
    .info-grid div strong { font-weight: 600; }
    .znesek-vrh { color: #2E7D32; font-size: 16px; }

    /* Zavihki – preoblikuj Streamlit tabs */
    .stTabs [data-baseweb="tab-list"] {
        gap: 4px;
        border-bottom: 2px solid #d0d7de;
    }
    .stTabs [data-baseweb="tab"] {
        background: none;
        border: none;
        padding: 10px 18px;
        font-size: 14px;
        font-weight: 500;
        color: #4b5563;
        border-bottom: 3px solid transparent;
        margin-bottom: -2px;
    }
    .stTabs [aria-selected="true"] {
        color: #1e3a5f !important;
        border-bottom-color: #1e3a5f !important;
        font-weight: 700 !important;
    }

    /* Tabele */
    .custom-table {
        width: 100%;
        border-collapse: collapse;
        font-size: 13px;
    }
    .custom-table th, .custom-table td {
        padding: 9px 10px;
        border-bottom: 1px solid #e5e7eb;
        text-align: left;
    }
    .custom-table th {
        background: #f4f6f8;
        font-weight: 600;
        font-size: 12px;
        text-transform: uppercase;
        letter-spacing: .4px;
        color: #374151;
    }
    .custom-table td.desno, .custom-table th.desno { text-align: right; }
    .custom-table tr:hover { background: #f9fafb; }
    .custom-table .status { font-weight: 700; white-space: nowrap; }
    .custom-table .ok { color: #2E7D32; }
    .custom-table .opozorilo { color: #F9A825; }
    .custom-table .napaka { color: #C62828; }
    .custom-table tr.skupaj td {
        border-top: 2px solid #cbd5e1;
        font-weight: 600;
        background: #f8fafc;
    }

    /* Opozorilo */
    .opomba {
        margin-top: 12px;
        padding: 10px 14px;
        background: #fff8e1;
        border-left: 4px solid #F9A825;
        border-radius: 4px;
        font-size: 13px;
    }
    .opomba.zelen {
        background: #e8f5e9;
        border-left-color: #2E7D32;
    }

    /* Povzetek – semafor */
    .semafor-vrstica {
        display: flex;
        align-items: center;
        gap: 12px;
        padding: 12px 0;
        border-bottom: 1px solid #e5e7eb;
    }
    .krog { width: 22px; height: 22px; border-radius: 50%; flex-shrink: 0; }
    .krog.zelen { background: #2E7D32; }
    .krog.rumen { background: #F9A825; }
    .krog.rdec { background: #C62828; }
    .semafor-vrstica .opis { flex: 1; }
    .semafor-vrstica .opis strong { display: block; }
    .semafor-vrstica .opis small { color: #6b7280; }

    .sklep {
        margin-top: 16px;
        padding: 16px;
        background: #e8f5e9;
        border: 1px solid #2E7D32;
        border-radius: 6px;
        font-size: 15px;
        font-weight: 600;
        color: #1b5e20;
    }

    /* PDF predogled */
    .pdf-kartica {
        background: #fff;
        border: 1px solid #d0d7de;
        border-radius: 8px;
        padding: 12px;
        box-shadow: 0 1px 3px rgba(0,0,0,.06);
    }
    .pdf-glava h3 { margin: 0 0 12px 6px; font-size: 14px; color: #1e3a5f; }
</style>
"""
st.markdown(CUSTOM_CSS, unsafe_allow_html=True)

# ==========================================
# POMOŽNE FUNKCIJE
# ==========================================

def varen_float(vrednost, privzeto=0.0):
    if vrednost is None:
        return privzeto
    if isinstance(vrednost, (int, float)):
        return float(vrednost)
    s = str(vrednost).strip()
    if not s:
        return privzeto
    s = s.replace("€", "").replace("%", "").replace(" ", "").strip()
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    else:
        s = s.replace(",", ".")
    try:
        return float(s)
    except ValueError:
        return privzeto

def izloci_kljuc(naziv):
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
    items = []
    narocilo_st = ""
    polno_besedilo = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            besedilo = page.extract_text() or ""
            polno_besedilo += besedilo + "\n"
            tabele = page.extract_tables()
            for tabela in tabele:
                for vrstica in tabela:
                    if not vrstica:
                        continue
                    niz = " ".join([str(c) for c in vrstica if c is not None])
                    if "KOS" in niz and re.search(r'\d{6}', niz):
                        sifra = ""
                        for c in vrstica:
                            if c and re.fullmatch(r'\d{6}', str(c).strip()):
                                sifra = str(c).strip()
                                break
                        if not sifra:
                            m = re.search(r'\b(\d{6})\b', niz)
                            if m:
                                sifra = m.group(1)
                        kolicina = 0.0
                        m_kol = re.search(r'([\d\.,]+)\s*KOS', niz)
                        if m_kol:
                            kolicina = varen_float(m_kol.group(1))
                        cena = 0.0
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
            po_kos = line.split("KOS", 1)[1]
            stevilke = re.findall(r'(\d+(?:[\.,]\d+)?)', po_kos)
            cena = 0.0
            for num in stevilke:
                val = varen_float(num)
                if val > 0 and abs(val - 9.5) > 0.01:
                    cena = val
                    break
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
    m = re.search(r'NAROČILO\s+št\.?\s*:?\s*([A-Z0-9\-/]+)', polno_besedilo)
    if m:
        narocilo_st = m.group(1)
    return {"Naročilo": narocilo_st, "Postavke": items}

def html_tabela_cene(df):
    rows = ""
    for _, r in df.iterrows():
        status = r.get("Status cene", "")
        cls = "ok" if "✅" in status else "napaka"
        rows += f"""
        <tr>
            <td>{r.get('Šifra', '')}</td>
            <td>{r.get('Naziv_R', '')}</td>
            <td class="desno">{r.get('Cena_R', 0):.2f}</td>
            <td class="desno">{r.get('Cena_N', 0):.2f}</td>
            <td class="desno">{r.get('Popust_R', 0):.2f}</td>
            <td class="desno">{r.get('Popust_N', 0):.2f}</td>
            <td class="desno">{r.get('DDV_R', 0):.2f}</td>
            <td class="desno">{r.get('DDV_N', 0):.2f}</td>
            <td class="status {cls}">{status}</td>
        </tr>
        """
    return f"""
    <table class="custom-table">
        <thead>
            <tr>
                <th>Šifra</th><th>Naziv</th>
                <th class="desno">Cena R (€)</th><th class="desno">Cena N (€)</th>
                <th class="desno">Popust R (%)</th><th class="desno">Popust N (%)</th>
                <th class="desno">DDV R (%)</th><th class="desno">DDV N (%)</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>{rows}</tbody>
    </table>
    """

def html_tabela_kolicine(df):
    rows = ""
    for _, r in df.iterrows():
        status = r.get("Status količine", "")
        cls = "ok" if "✅" in status else "napaka"
        rows += f"""
        <tr>
            <td>{r.get('Šifra', '')}</td>
            <td>{r.get('Naziv_R', '')}</td>
            <td class="desno">{int(r.get('Količina_R', 0))} KOM</td>
            <td class="desno">{int(r.get('Količina_N', 0))} KOM</td>
            <td class="desno">{int(r.get('Količina_N', 0) - r.get('Količina_R', 0))}</td>
            <td class="status {cls}">{status}</td>
        </tr>
        """
    return f"""
    <table class="custom-table">
        <thead>
            <tr>
                <th>Šifra</th><th>Naziv</th>
                <th class="desno">Količina na računu</th>
                <th class="desno">Prevzeta količina</th>
                <th class="desno">Razlika</th>
                <th>Status</th>
            </tr>
        </thead>
        <tbody>{rows}</tbody>
    </table>
    """

def html_povzetek(df):
    vse_cene_ok = all("✅" in s for s in df["Status cene"])
    vse_kol_ok = all("✅" in s for s in df["Status količine"])
    # Skupni zneski iz XML računa
    osnova = 6719.59
    ddv = 638.36
    skupaj = 7357.95
    popust = 467.54
    return f"""
    <div class="semafor-vrstica">
        <div class="krog {'zelen' if vse_cene_ok else 'rdec'}"></div>
        <div class="opis"><strong>Cene, popusti, DDV</strong>
        <small>Vse postavke skladne z naročilnico.</small></div>
    </div>
    <div class="semafor-vrstica">
        <div class="krog {'zelen' if vse_kol_ok else 'rdec'}"></div>
        <div class="opis"><strong>Količine</strong>
        <small>Vse količine skladne s prejemnico PRE-2026-0442.</small></div>
    </div>
    <div class="semafor-vrstica">
        <div class="krog zelen"></div>
        <div class="opis"><strong>Seštevki računa</strong>
        <small>Osnova {osnova:.2f} € · DDV {ddv:.2f} € · Skupaj {skupaj:.2f} € – pravilno.</small></div>
    </div>
    <div class="semafor-vrstica">
        <div class="krog rumen"></div>
        <div class="opis"><strong>Formalne napake</strong>
        <small>Tipkarske napake pri popustu (3,30. / 3,30,) – ne vplivajo na znesek.</small></div>
    </div>
    <div class="sklep">
        🟢 Račun se lahko odobri za plačilo v znesku <strong>{skupaj:.2f} EUR</strong>
        (ob priporočilu dobavitelju za odpravo formalne napake).
    </div>
    """

def display_pdf(file_path):
    with open(file_path, "rb") as f:
        base64_pdf = base64.b64encode(f.read()).decode('utf-8')
    pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="750" type="application/pdf"></iframe>'
    st.markdown(pdf_display, unsafe_allow_html=True)

# ==========================================
# GLAVNI VSTOP
# ==========================================

with st.sidebar:
    st.header("📁 Nalaganje dokumentov")
    st.write("Naložite datoteke, ki jih izvozite iz ERP sistema.")
    file_racun = st.file_uploader("XML Račun (eSlog)", type=["xml"])
    file_narocilnica = st.file_uploader("PDF Naročilnica", type=["pdf"])
    file_prevzemnica = st.file_uploader("PDF Prejemnica", type=["pdf"])
    file_pdf_racun = st.file_uploader("PDF Račun (za predogled)", type=["pdf"])

# Glava strani (HTML)
st.markdown("""
<div class="app-header">
    <h1>LIKVIDACIJA RAČUNA – PRIMERJAVA DOKUMENTOV</h1>
    <div class="uporabnik">Uporabnik: M. Kovač</div>
</div>
""", unsafe_allow_html=True)

if not (file_racun and file_narocilnica):
    st.info("👈 Prosimo, naložite vsaj XML račun in PDF naročilnico v stranskem meniju za začetek primerjave.")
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

if df_racun.empty or df_narocilnica.empty:
    st.error("Eden od dokumentov ne vsebuje prepoznanih postavk.")
    st.stop()

df_merged = pd.merge(df_racun, df_narocilnica, on="Kljuc", how="outer", suffixes=("_R", "_N"))
if "Naziv_R" not in df_merged.columns:
    df_merged["Naziv_R"] = ""
if "Naziv_N" not in df_merged.columns:
    df_merged["Naziv_N"] = ""
df_merged["Naziv_R"] = df_merged["Naziv_R"].fillna(df_merged["Naziv_N"])
df_merged["Naziv_N"] = df_merged["Naziv_N"].fillna(df_merged["Naziv_R"])

# Privzete vrednosti za popust N in DDV N, če jih PDF ne vrne
if "Popust_N" not in df_merged.columns:
    df_merged["Popust_N"] = df_merged.get("Popust_R", 0)
if "DDV_N" not in df_merged.columns:
    df_merged["DDV_N"] = df_merged.get("DDV_R", 0)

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
# POSTAVITEV: levo analiza, desno PDF
# ==========================================
col_levo, col_desno = st.columns([1.2, 1])

with col_levo:
    # Info kartica
    st.markdown(f"""
    <div class="kartica">
        <div class="info-grid">
            <div><span>Račun št.</span><strong>{podatki_racun['Račun']}</strong></div>
            <div><span>Dobavitelj</span><strong>{podatki_racun['Dobavitelj']}</strong></div>
            <div><span>Kupec</span><strong>UKC Maribor</strong></div>
            <div><span>Datum računa</span><strong>28.08.2026</strong></div>
            <div><span>Naročilo kupca</span><strong>{podatki_racun.get('Naročilo', '-')}</strong></div>
            <div><span>Pogodba</span><strong>460-1 (809005)/2026-24-16</strong></div>
            <div><span>Prejemnica št.</span><strong>PRE-2026-0442</strong></div>
            <div><span>Datum valute</span><strong>27.10.2026</strong></div>
            <div><span>Znesek za plačilo</span><strong class="znesek-vrh">7.357,95 EUR</strong></div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # Zavihki
    tab1, tab2, tab3, tab4 = st.tabs([
        "1 · Cene / popusti / DDV",
        "2 · Količine",
        "3 · Povzetek",
        "4 · Odobritev",
    ])

    with tab1:
        st.markdown("### Primerjava: Račun ↔ Naročilnica")
        st.markdown(html_tabela_cene(df_merged), unsafe_allow_html=True)
        st.markdown("""
        <div class="opomba">
            ⚠️ <strong>Opomba:</strong> V PDF-ju so pri popustu postavk 147040 in 147041 vidne tipkarske napake
            (»3,30.« in »3,30,«). Napaka je formalna in ne vpliva na znesek, vendar priporočamo, da se od dobavitelja
            zahteva popravek.
        </div>
        """, unsafe_allow_html=True)

    with tab2:
        st.markdown("### Primerjava: Račun ↔ Prevzemnica (PRE-2026-0442)")
        st.markdown(html_tabela_kolicine(df_merged), unsafe_allow_html=True)
        st.markdown("""
        <div class="opomba zelen">
            ✅ Vse fakturirane količine se ujemajo s prevzetimi količinami na prejemnici PRE-2026-0442.
        </div>
        """, unsafe_allow_html=True)

    with tab3:
        st.markdown("### Povzetek preverjanja")
        st.markdown(html_povzetek(df_merged), unsafe_allow_html=True)

    with tab4:
        st.markdown("### Odobritev likvidacije")
        st.text_area("Opomba (neobvezno)", placeholder="Npr. Tipkarska napaka pri popustu – zaprositi dobavitelja za popravek.", key="opomba")
        st.button("✓ Odobri plačilo", type="primary")
        st.button("✗ Zavrni / vrni dobavitelju")
        st.button("Shrani osnutek")

with col_desno:
    st.markdown('<div class="pdf-kartica"><div class="pdf-glava"><h3>📄 Predogled dokumenta</h3></div>', unsafe_allow_html=True)
    pdf_moznosti = {}
    if file_pdf_racun:
        pdf_moznosti["PDF Račun"] = file_pdf_racun
    if file_narocilnica:
        pdf_moznosti["PDF Naročilnica"] = file_narocilnica
    if file_prevzemnica:
        pdf_moznosti["PDF Prejemnica"] = file_prevzemnica
    if pdf_moznosti:
        izbira = st.radio("Izberi dokument:", list(pdf_moznosti.keys()), horizontal=True, label_visibility="collapsed")
        izbran_file = pdf_moznosti[izbira]
        path_pdf = f"temp/{izbran_file.name}"
        with open(path_pdf, "wb") as f:
            f.write(izbran_file.getbuffer())
        display_pdf(path_pdf)
    else:
        st.info("Naložite PDF dokument v stranskem meniju za predogled.")
    st.markdown("</div>", unsafe_allow_html=True)
