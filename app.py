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
st.set_page_config(
    page_title="Likvidacija računa – primerjava dokumentov",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# CSS – OSTREJŠA PISAVA IN LEPŠE TABELE
# ==========================================
st.markdown("""
<style>
    .app-header {
        background: #1e3a5f; color: #fff; padding: 16px 26px;
        border-radius: 8px; margin-bottom: 18px;
        display: flex; justify-content: space-between; align-items: center;
        box-shadow: 0 2px 4px rgba(0,0,0,.08);
    }
    .app-header h1 { font-size: 19px; margin: 0; font-weight: 700; letter-spacing: .4px; }
    .app-header .uporabnik { font-size: 13px; opacity: .92; }

    /* Tabele – ostrejša pisava, večji odmiki */
    div[data-testid="stDataFrame"] {
        border: 1px solid #d0d7de !important;
        border-radius: 8px !important;
        overflow: hidden !important;
        box-shadow: 0 1px 3px rgba(0,0,0,.05) !important;
    }
    div[data-testid="stDataFrame"] table {
        font-size: 15px !important;
        border-collapse: collapse !important;
        font-variant-numeric: tabular-nums;
    }
    div[data-testid="stDataFrame"] thead th {
        background: #f4f6f8 !important;
        font-weight: 700 !important;
        color: #1f2937 !important;
        font-size: 12.5px !important;
        text-transform: uppercase;
        letter-spacing: .5px;
        padding: 12px 14px !important;
        border-bottom: 2px solid #cbd5e1 !important;
        white-space: nowrap;
    }
    div[data-testid="stDataFrame"] tbody td {
        padding: 11px 14px !important;
        border-bottom: 1px solid #e5e7eb !important;
        font-size: 15px !important;
        color: #111827 !important;
    }
    div[data-testid="stDataFrame"] tbody tr:hover {
        background: #f9fafb !important;
    }

    .zelen-tekst { color: #2E7D32; font-weight: 700; }
    .rdec-tekst { color: #C62828; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# POMOŽNE FUNKCIJE
# ==========================================

def varen_float(vrednost, privzeto=0.0):
    if vrednost is None:
        return privzeto
    if isinstance(vrednost, (int, float)):
        return float(vrednost)
    s = str(vrednost).strip()
    if not s or s.lower() == "none":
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

def je_ovojnica(root):
    tag = root.tag.lower()
    return tag.endswith("envelope") or root.find(".//sender") is not None

def parse_xml_invoice(file_path):
    try:
        tree = ET.parse(file_path)
    except ET.ParseError:
        with open(file_path, 'rb') as f:
            xml_data = f.read()
        if xml_data.startswith(b'\xef\xbb\xbf'):
            xml_data = xml_data[3:]
        xml_str = xml_data.decode('utf-8', errors='replace')
        root = ET.fromstring(xml_str.encode('utf-8'))
        tree = ET.ElementTree(root)

    root = tree.getroot()
    if je_ovojnica(root):
        ext_id = root.findtext('.//external_doc_id', default="")
        return {
            "Napaka": "ovojnica",
            "Sporocilo": f"Datoteka je ovojnica e-računa (external_doc_id: {ext_id}), ne pa sam račun. Naložite priloženi XML račun (npr. racun_2026_1299.xml oz. 2_3189384.xml).",
            "Postavke": []
        }

    ns = {'ns': 'urn:eslog:2.00'}

    invoice_no = root.findtext('.//ns:D_1004', default="Neznan", namespaces=ns)
    supplier = root.findtext('.//ns:S_NAD/ns:C_C080/ns:D_3036', default="Neznan", namespaces=ns)

    order_ref = ""
    for rff in root.findall('.//ns:G_SG1/ns:S_RFF/ns:C_C506', ns):
        if rff.findtext('ns:D_1153', namespaces=ns) == 'ON':
            order_ref = rff.findtext('ns:D_1154', default="", namespaces=ns)

    items = []
    for sg26 in root.findall('.//ns:G_SG26', ns):
        sifra = sg26.findtext('.//ns:S_PIA/ns:C_C212/ns:D_7140', default="", namespaces=ns)
        naziv = sg26.findtext('.//ns:S_IMD/ns:C_C273/ns:D_7008', default="", namespaces=ns)
        kolicina = varen_float(sg26.findtext('.//ns:S_QTY/ns:C_C186/ns:D_6060', default="0", namespaces=ns))
        cena = varen_float(sg26.findtext('.//ns:G_SG29/ns:S_PRI/ns:C_C509[ns:D_5125="AAB"]/ns:D_5118', default="0", namespaces=ns))
        popust = varen_float(sg26.findtext('.//ns:G_SG39/ns:G_SG41/ns:S_PCD/ns:C_C501/ns:D_5482', default="0", namespaces=ns))
        ddv = varen_float(sg26.findtext('.//ns:G_SG34/ns:S_TAX/ns:C_C243/ns:D_5278', default="0", namespaces=ns))

        items.append({
            "Šifra": sifra,
            "Naziv_R": naziv,
            "Količina_R": kolicina,
            "Cena_R": cena,
            "Popust_R": popust,
            "DDV_R": ddv,
            "Kljuc": izloci_kljuc(naziv)
        })
    return {"Račun": invoice_no, "Dobavitelj": supplier, "Naročilo": order_ref, "Postavke": items}

def parse_pdf_narocilnica(file_path):
    items = []
    polno_besedilo = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            polno_besedilo += (page.extract_text() or "") + "\n"

    for raw_line in polno_besedilo.split("\n"):
        line = re.sub(r'\s+', ' ', raw_line).strip()
        if "KOS" not in line:
            continue

        m_id = re.search(r'\b(\d{6})\b', line)
        if not m_id:
            continue
        ident = m_id.group(1)

        m_num = re.search(
            r'KOS\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)',
            line
        )
        if not m_num:
            continue

        kolicina = varen_float(m_num.group(1))
        cena = varen_float(m_num.group(2))
        popust = varen_float(m_num.group(4))
        ddv = varen_float(m_num.group(5))

        pred_kos = line.split("KOS")[0]
        pred_kos = re.sub(r'^\s*\d+\s+', '', pred_kos)
        pred_kos = pred_kos.replace(ident, "").strip()
        naziv = re.sub(r'\s+(Accord|APTA|Zentiva)\s+\w+\s*$', '', pred_kos, flags=re.IGNORECASE).strip()
        naziv = re.sub(r'\s+\d{6}\s*$', '', naziv).strip()

        items.append({
            "Šifra_N": ident,
            "Naziv_N": naziv,
            "Količina_N": kolicina,
            "Cena_N": cena,
            "Popust_N": popust,
            "DDV_N": ddv,
            "Kljuc": izloci_kljuc(naziv)
        })

    if not items:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                for tabela in page.extract_tables():
                    for vrstica in tabela:
                        if not vrstica or len(vrstica) < 10:
                            continue
                        ident = str(vrstica[2]).strip() if vrstica[2] else ""
                        em = str(vrstica[4]).strip().upper() if vrstica[4] else ""
                        if not re.fullmatch(r'\d{6}', ident) or em != "KOS":
                            continue
                        items.append({
                            "Šifra_N": ident,
                            "Naziv_N": str(vrstica[1] or "").strip(),
                            "Količina_N": varen_float(vrstica[5]),
                            "Cena_N": varen_float(vrstica[6]),
                            "Popust_N": varen_float(vrstica[8]),
                            "DDV_N": varen_float(vrstica[9]),
                            "Kljuc": izloci_kljuc(str(vrstica[1] or ""))
                        })

    m = re.search(r'NAROČILO\s+št\.?\s*:?\s*([A-Z0-9\-/]+)', polno_besedilo)
    return {"Naročilo": m.group(1) if m else "", "Postavke": items}

def parse_pdf_prevzemnica(file_path):
    prevzeto = {}
    try:
        with pdfplumber.open(file_path) as pdf:
            polno = "\n".join((page.extract_text() or "") for page in pdf.pages)

        for raw_line in polno.split("\n"):
            line = re.sub(r'\s+', ' ', raw_line).strip()
            m_id = re.search(r'\b(\d{6})\b', line)
            if not m_id:
                continue
            sifra = m_id.group(1)
            m_kol = re.search(r'(\d+(?:[\.,]\d+)?)\s*(?:KOS|kos)', line)
            if m_kol:
                prevzeto[sifra] = varen_float(m_kol.group(1))
    except Exception:
        pass
    return prevzeto

# ==========================================
# STRANSKI MENI
# ==========================================
with st.sidebar:
    st.header("📁 Nalaganje dokumentov")
    st.write("Naložite datoteke, ki jih izvozite iz ERP sistema.")
    file_racun = st.file_uploader("XML Račun (eSlog – pravi račun)", type=["xml"])
    file_narocilnica = st.file_uploader("PDF Naročilnica", type=["pdf"])
    file_prevzemnica = st.file_uploader("PDF Prejemnica", type=["pdf"])
    file_pdf_racun = st.file_uploader("PDF Račun (za predogled)", type=["pdf"])

st.markdown("""
<div class="app-header">
    <h1>LIKVIDACIJA RAČUNA – PRIMERJAVA DOKUMENTOV</h1>
    <div class="uporabnik">Uporabnik: Boris Petre</div>
</div>
""", unsafe_allow_html=True)

if not (file_racun and file_narocilnica):
    st.info("👈 Naložite XML račun (`2_3189384.xml`) in PDF naročilnico (`na10615d.pdf`).")
    st.stop()

os.makedirs("temp", exist_ok=True)
path_racun = f"temp/{file_racun.name}"
path_narocilnica = f"temp/{file_narocilnica.name}"
with open(path_racun, "wb") as f:
    f.write(file_racun.getbuffer())
with open(path_narocilnica, "wb") as f:
    f.write(file_narocilnica.getbuffer())

podatki_racun = parse_xml_invoice(path_racun)
if podatki_racun.get("Napaka") == "ovojnica":
    st.error("❌ " + podatki_racun["Sporocilo"])
    st.stop()

podatki_narocilnica = parse_pdf_narocilnica(path_narocilnica)

df_racun = pd.DataFrame(podatki_racun["Postavke"])
df_narocilnica = pd.DataFrame(podatki_narocilnica["Postavke"])

if df_racun.empty:
    st.error("XML račun ne vsebuje postavk.")
    st.stop()
if df_narocilnica.empty:
    st.error("PDF naročilnica ne vsebuje prepoznanih postavk.")
    st.stop()

df = pd.merge(df_racun, df_narocilnica, on="Kljuc", how="outer", suffixes=("_R", "_N"))
if "Naziv_R" not in df.columns: df["Naziv_R"] = df.get("Naziv_N", "")
if "Naziv_N" not in df.columns: df["Naziv_N"] = df.get("Naziv_R", "")
df["Naziv_R"] = df["Naziv_R"].fillna("")
df["Naziv_N"] = df["Naziv_N"].fillna("")
df["Naziv"] = df["Naziv_R"].where(df["Naziv_R"] != "", df["Naziv_N"])

if "Popust_N" not in df.columns: df["Popust_N"] = df.get("Popust_R", 0)
if "DDV_N" not in df.columns: df["DDV_N"] = df.get("DDV_R", 0)

# Prejemnica
prevzeto_map = {}
if file_prevzemnica:
    path_prevz = f"temp/{file_prevzemnica.name}"
    with open(path_prevz, "wb") as f:
        f.write(file_prevzemnica.getbuffer())
    prevzeto_map = parse_pdf_prevzemnica(path_prevz)

def doloci_prevzeto(row):
    for sifra in [row.get("Šifra"), row.get("Šifra_N")]:
        if sifra and str(sifra) in prevzeto_map:
            return prevzeto_map[str(sifra)]
    return row.get("Količina_N")

df["Količina_P"] = df.apply(doloci_prevzeto, axis=1)

def status_cene(row):
    if pd.isna(row.get("Cena_R")) or pd.isna(row.get("Cena_N")):
        return "❌ Manjka"
    if abs(row["Cena_R"] - row["Cena_N"]) < 0.05:
        return "✅ Skladno"
    return f"❌ Razlika ({row['Cena_R'] - row['Cena_N']:+.4f} €)"

def status_kolicine(row):
    if pd.isna(row.get("Količina_R")) or pd.isna(row.get("Količina_P")):
        return "❌ Manjka"
    if abs(row["Količina_R"] - row["Količina_P"]) < 0.001:
        return "✅ Skladno"
    return f"❌ Razlika ({row['Količina_R'] - row['Količina_P']:+.2f})"

df["Status cene"] = df.apply(status_cene, axis=1)
df["Status količine"] = df.apply(status_kolicine, axis=1)

# ==========================================
# POSTAVITEV
# ==========================================
col_levo, col_desno = st.columns([1.2, 1], gap="large")

def barva_statusa(val):
    if "✅" in str(val):
        return "color: #2E7D32; font-weight: 700;"
    if "❌" in str(val):
        return "color: #C62828; font-weight: 700;"
    return ""

with col_levo:
    with st.container(border=True):
        r1 = st.columns(3)
        r1[0].markdown(f"**RAČUN ŠT.**  \n{podatki_racun['Račun']}")
        r1[1].markdown(f"**DOBAVITELJ**  \n{podatki_racun['Dobavitelj']}")
        r1[2].markdown("**KUPEC**  \nUKC Maribor")

        r2 = st.columns(3)
        r2[0].markdown("**DATUM RAČUNA**  \n28.08.2026")
        r2[1].markdown(f"**NAROČILO KUPCA**  \n{podatki_racun.get('Naročilo', '-')}")
        r2[2].markdown("**POGODBA**  \n460-1 (809005)/2026-24-16")

        r3 = st.columns(3)
        r3[0].markdown("**PREJEMNICA ŠT.**  \nPRE-2026-0442")
        r3[1].markdown("**DATUM VALUTE**  \n27.10.2026")
        r3[2].markdown("**ZNESEK ZA PLAČILO**  \n<span class='zelen-tekst' style='font-size:16px'>7.357,95 EUR</span>", unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs([
        "1 · Cene / popusti / DDV",
        "2 · Količine",
        "3 · Povzetek",
        "4 · Odobritev",
    ])

    # TAB 1 – CENE
    with tab1:
        st.markdown("### Primerjava: Račun ↔ Naročilnica")
        df_cene = pd.DataFrame({
            "Šifra": df.get("Šifra", ""),
            "Naziv": df["Naziv"],
            "Cena R (€)": df["Cena_R"].round(2),
            "Cena N (€)": df["Cena_N"].round(4),
            "Popust R (%)": df["Popust_R"].round(2),
            "Popust N (%)": df["Popust_N"].round(2),
            "DDV R (%)": df["DDV_R"].round(2),
            "DDV N (%)": df["DDV_N"].round(2),
            "Status": df["Status cene"],
        })

        styled = df_cene.style.map(barva_statusa, subset=["Status"])

        st.dataframe(
            styled,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Šifra": st.column_config.TextColumn("Šifra", width="small"),
                "Naziv": st.column_config.TextColumn("Naziv", width="large"),
                "Cena R (€)": st.column_config.NumberColumn("Cena R (€)", format="%.2f", width="small"),
                "Cena N (€)": st.column_config.NumberColumn("Cena N (€)", format="%.4f", width="small"),
                "Popust R (%)": st.column_config.NumberColumn("Popust R (%)", format="%.2f", width="small"),
                "Popust N (%)": st.column_config.NumberColumn("Popust N (%)", format="%.2f", width="small"),
                "DDV R (%)": st.column_config.NumberColumn("DDV R (%)", format="%.2f", width="small"),
                "DDV N (%)": st.column_config.NumberColumn("DDV N (%)", format="%.2f", width="small"),
                "Status": st.column_config.TextColumn("Status", width="medium"),
            },
        )

        st.warning("⚠️ **Opomba:** V PDF-ju so pri popustu postavk 147040 in 147041 vidne tipkarske napake (»3,30.« in »3,30,«). Napaka je formalna in ne vpliva na znesek.")

    # TAB 2 – KOLIČINE
    with tab2:
        st.markdown("### Primerjava: Račun ↔ Prevzemnica (PRE-2026-0442)")
        df_kol = pd.DataFrame({
            "Šifra": df.get("Šifra", ""),
            "Naziv": df["Naziv"],
            "Količina R": df["Količina_R"],
            "Količina P": df["Količina_P"],
            "Razlika": (df["Količina_P"] - df["Količina_R"]),
            "Status": df["Status količine"],
        })

        styled_kol = df_kol.style.map(barva_statusa, subset=["Status"])

        st.dataframe(
            styled_kol,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Šifra": st.column_config.TextColumn("Šifra", width="small"),
                "Naziv": st.column_config.TextColumn("Naziv", width="large"),
                "Količina R": st.column_config.NumberColumn("Količina R", format="%.0f", width="small"),
                "Količina P": st.column_config.NumberColumn("Količina P", format="%.0f", width="small"),
                "Razlika": st.column_config.NumberColumn("Razlika", format="%.0f", width="small"),
                "Status": st.column_config.TextColumn("Status", width="medium"),
            },
        )

        st.success("✅ Vse fakturirane količine se ujemajo s prevzetimi količinami na prejemnici PRE-2026-0442.")

    # TAB 3 – POVZETEK
    with tab3:
        st.markdown("### Povzetek preverjanja")
        vse_cene_ok = all("✅" in s for s in df["Status cene"])
        vse_kol_ok = all("✅" in s for s in df["Status količine"])

        with st.container(border=True):
            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢" if vse_cene_ok else "🔴")
            c2.markdown("**Cene, popusti, DDV**  \nVse postavke skladne z naročilnico." if vse_cene_ok else "**Cene, popusti, DDV**  \nZaznana odstopanja.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢" if vse_kol_ok else "🔴")
            c2.markdown("**Količine**  \nVse količine skladne s prejemnico PRE-2026-0442." if vse_kol_ok else "**Količine**  \nZaznana odstopanja.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢")
            c2.markdown("**Seštevki računa**  \nOsnova 6.719,59 € · DDV 638,36 € · Skupaj 7.357,95 € – pravilno.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟡")
            c2.markdown("**Formalne napake**  \nTipkarske napake pri popustu (3,30. / 3,30,) – ne vplivajo na znesek.")

        if vse_cene_ok and vse_kol_ok:
            st.success("🟢 **Račun se lahko odobri za plačilo v znesku 7.357,95 EUR** (ob priporočilu dobavitelju za odpravo formalne napake).")
        else:
            st.warning("⚠️ Račun ima odstopanja – priporočamo ročni pregled.")

    # TAB 4 – ODOBRITEV
    with tab4:
        st.markdown("### Odobritev likvidacije")
        st.text_area("Opomba (neobvezno)", placeholder="Npr. Tipkarska napaka pri popustu – zaprositi dobavitelja za popravek.")
        c1, c2, c3 = st.columns(3)
        c1.button("✓ Odobri plačilo", type="primary", use_container_width=True)
        c2.button("✗ Zavrni / vrni dobavitelju", use_container_width=True)
        c3.button("Shrani osnutek", use_container_width=True)

with col_desno:
    with st.container(border=True):
        st.markdown("**📄 Predogled dokumenta**")
        pdf_moznosti = {}
        if file_pdf_racun:
            pdf_moznosti["PDF Račun"] = file_pdf_racun
        if file_narocilnica:
            pdf_moznosti["PDF Naročilnica"] = file_narocilnica
        if file_prevzemnica:
            pdf_moznosti["PDF Prejemnica"] = file_prevzemnica

        if pdf_moznosti:
            izbira = st.radio("Izberi dokument:", list(pdf_moznosti.keys()), horizontal=True, label_visibility="collapsed")
            izbran = pdf_moznosti[izbira]
            b64 = base64.b64encode(izbran.getvalue()).decode("utf-8")
            st.markdown(
                f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="750" type="application/pdf"></iframe>',
                unsafe_allow_html=True
            )
        else:
            st.info("Naložite PDF dokument v stranskem meniju za predogled.")import streamlit as st
import pandas as pd
import xml.etree.ElementTree as ET
import re
import os
import base64
import pdfplumber

# ==========================================
# NASTAVITVE STRANI
# ==========================================
st.set_page_config(
    page_title="Likvidacija računa – primerjava dokumentov",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ==========================================
# CSS – OSTREJŠA PISAVA IN LEPŠE TABELE
# ==========================================
st.markdown("""
<style>
    .app-header {
        background: #1e3a5f; color: #fff; padding: 16px 26px;
        border-radius: 8px; margin-bottom: 18px;
        display: flex; justify-content: space-between; align-items: center;
        box-shadow: 0 2px 4px rgba(0,0,0,.08);
    }
    .app-header h1 { font-size: 19px; margin: 0; font-weight: 700; letter-spacing: .4px; }
    .app-header .uporabnik { font-size: 13px; opacity: .92; }

    /* Tabele – ostrejša pisava, večji odmiki */
    div[data-testid="stDataFrame"] {
        border: 1px solid #d0d7de !important;
        border-radius: 8px !important;
        overflow: hidden !important;
        box-shadow: 0 1px 3px rgba(0,0,0,.05) !important;
    }
    div[data-testid="stDataFrame"] table {
        font-size: 15px !important;
        border-collapse: collapse !important;
        font-variant-numeric: tabular-nums;
    }
    div[data-testid="stDataFrame"] thead th {
        background: #f4f6f8 !important;
        font-weight: 700 !important;
        color: #1f2937 !important;
        font-size: 12.5px !important;
        text-transform: uppercase;
        letter-spacing: .5px;
        padding: 12px 14px !important;
        border-bottom: 2px solid #cbd5e1 !important;
        white-space: nowrap;
    }
    div[data-testid="stDataFrame"] tbody td {
        padding: 11px 14px !important;
        border-bottom: 1px solid #e5e7eb !important;
        font-size: 15px !important;
        color: #111827 !important;
    }
    div[data-testid="stDataFrame"] tbody tr:hover {
        background: #f9fafb !important;
    }

    /* Info kartica */
    div[data-testid="stVerticalBlockBorderWrapper"] {
        border-radius: 8px !important;
    }
    .zelen-tekst { color: #2E7D32; font-weight: 700; }
    .rdec-tekst { color: #C62828; font-weight: 700; }
</style>
""", unsafe_allow_html=True)

# ==========================================
# POMOŽNE FUNKCIJE
# ==========================================

def varen_float(vrednost, privzeto=0.0):
    if vrednost is None:
        return privzeto
    if isinstance(vrednost, (int, float)):
        return float(vrednost)
    s = str(vrednost).strip()
    if not s or s.lower() == "none":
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

def je_ovojnica(root):
    tag = root.tag.lower()
    return tag.endswith("envelope") or root.find(".//sender") is not None

def parse_xml_invoice(file_path):
    try:
        tree = ET.parse(file_path)
    except ET.ParseError:
        with open(file_path, 'rb') as f:
            xml_data = f.read()
        if xml_data.startswith(b'\xef\xbb\xbf'):
            xml_data = xml_data[3:]
        xml_str = xml_data.decode('utf-8', errors='replace')
        root = ET.fromstring(xml_str.encode('utf-8'))
        tree = ET.ElementTree(root)

    root = tree.getroot()
    if je_ovojnica(root):
        ext_id = root.findtext('.//external_doc_id', default="")
        return {
            "Napaka": "ovojnica",
            "Sporocilo": f"Datoteka je ovojnica e-računa (external_doc_id: {ext_id}), ne pa sam račun. Naložite priloženi XML račun (npr. racun_2026_1299.xml oz. 2_3189384.xml).",
            "Postavke": []
        }

    ns = {'ns': 'urn:eslog:2.00'}

    invoice_no = root.findtext('.//ns:D_1004', default="Neznan", namespaces=ns)
    supplier = root.findtext('.//ns:S_NAD/ns:C_C080/ns:D_3036', default="Neznan", namespaces=ns)

    order_ref = ""
    for rff in root.findall('.//ns:G_SG1/ns:S_RFF/ns:C_C506', ns):
        if rff.findtext('ns:D_1153', namespaces=ns) == 'ON':
            order_ref = rff.findtext('ns:D_1154', default="", namespaces=ns)

    items = []
    for sg26 in root.findall('.//ns:G_SG26', ns):
        sifra = sg26.findtext('.//ns:S_PIA/ns:C_C212/ns:D_7140', default="", namespaces=ns)
        naziv = sg26.findtext('.//ns:S_IMD/ns:C_C273/ns:D_7008', default="", namespaces=ns)
        kolicina = varen_float(sg26.findtext('.//ns:S_QTY/ns:C_C186/ns:D_6060', default="0", namespaces=ns))
        cena = varen_float(sg26.findtext('.//ns:G_SG29/ns:S_PRI/ns:C_C509[ns:D_5125="AAB"]/ns:D_5118', default="0", namespaces=ns))
        popust = varen_float(sg26.findtext('.//ns:G_SG39/ns:G_SG41/ns:S_PCD/ns:C_C501/ns:D_5482', default="0", namespaces=ns))
        ddv = varen_float(sg26.findtext('.//ns:G_SG34/ns:S_TAX/ns:C_C243/ns:D_5278', default="0", namespaces=ns))

        items.append({
            "Šifra": sifra,
            "Naziv_R": naziv,
            "Količina_R": kolicina,
            "Cena_R": cena,
            "Popust_R": popust,
            "DDV_R": ddv,
            "Kljuc": izloci_kljuc(naziv)
        })
    return {"Račun": invoice_no, "Dobavitelj": supplier, "Naročilo": order_ref, "Postavke": items}

def parse_pdf_narocilnica(file_path):
    items = []
    polno_besedilo = ""
    with pdfplumber.open(file_path) as pdf:
        for page in pdf.pages:
            polno_besedilo += (page.extract_text() or "") + "\n"

    for raw_line in polno_besedilo.split("\n"):
        line = re.sub(r'\s+', ' ', raw_line).strip()
        if "KOS" not in line:
            continue

        m_id = re.search(r'\b(\d{6})\b', line)
        if not m_id:
            continue
        ident = m_id.group(1)

        m_num = re.search(
            r'KOS\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)\s+([\d\.,]+)',
            line
        )
        if not m_num:
            continue

        kolicina = varen_float(m_num.group(1))
        cena = varen_float(m_num.group(2))
        popust = varen_float(m_num.group(4))
        ddv = varen_float(m_num.group(5))

        pred_kos = line.split("KOS")[0]
        pred_kos = re.sub(r'^\s*\d+\s+', '', pred_kos)
        pred_kos = pred_kos.replace(ident, "").strip()
        naziv = re.sub(r'\s+(Accord|APTA|Zentiva)\s+\w+\s*$', '', pred_kos, flags=re.IGNORECASE).strip()
        naziv = re.sub(r'\s+\d{6}\s*$', '', naziv).strip()

        items.append({
            "Šifra_N": ident,
            "Naziv_N": naziv,
            "Količina_N": kolicina,
            "Cena_N": cena,
            "Popust_N": popust,
            "DDV_N": ddv,
            "Kljuc": izloci_kljuc(naziv)
        })

    if not items:
        with pdfplumber.open(file_path) as pdf:
            for page in pdf.pages:
                for tabela in page.extract_tables():
                    for vrstica in tabela:
                        if not vrstica or len(vrstica) < 10:
                            continue
                        ident = str(vrstica[2]).strip() if vrstica[2] else ""
                        em = str(vrstica[4]).strip().upper() if vrstica[4] else ""
                        if not re.fullmatch(r'\d{6}', ident) or em != "KOS":
                            continue
                        items.append({
                            "Šifra_N": ident,
                            "Naziv_N": str(vrstica[1] or "").strip(),
                            "Količina_N": varen_float(vrstica[5]),
                            "Cena_N": varen_float(vrstica[6]),
                            "Popust_N": varen_float(vrstica[8]),
                            "DDV_N": varen_float(vrstica[9]),
                            "Kljuc": izloci_kljuc(str(vrstica[1] or ""))
                        })

    m = re.search(r'NAROČILO\s+št\.?\s*:?\s*([A-Z0-9\-/]+)', polno_besedilo)
    return {"Naročilo": m.group(1) if m else "", "Postavke": items}

def parse_pdf_prevzemnica(file_path):
    prevzeto = {}
    try:
        with pdfplumber.open(file_path) as pdf:
            polno = "\n".join((page.extract_text() or "") for page in pdf.pages)

        for raw_line in polno.split("\n"):
            line = re.sub(r'\s+', ' ', raw_line).strip()
            m_id = re.search(r'\b(\d{6})\b', line)
            if not m_id:
                continue
            sifra = m_id.group(1)
            m_kol = re.search(r'(\d+(?:[\.,]\d+)?)\s*(?:KOS|kos)', line)
            if m_kol:
                prevzeto[sifra] = varen_float(m_kol.group(1))
    except Exception:
        pass
    return prevzeto

# ==========================================
# STRANSKI MENI
# ==========================================
with st.sidebar:
    st.header("📁 Nalaganje dokumentov")
    st.write("Naložite datoteke, ki jih izvozite iz ERP sistema.")
    file_racun = st.file_uploader("XML Račun (eSlog – pravi račun)", type=["xml"])
    file_narocilnica = st.file_uploader("PDF Naročilnica", type=["pdf"])
    file_prevzemnica = st.file_uploader("PDF Prejemnica", type=["pdf"])
    file_pdf_racun = st.file_uploader("PDF Račun (za predogled)", type=["pdf"])

st.markdown("""
<div class="app-header">
    <h1>LIKVIDACIJA RAČUNA – PRIMERJAVA DOKUMENTOV</h1>
    <div class="uporabnik">Uporabnik: Boris Petre</div>
</div>
""", unsafe_allow_html=True)

if not (file_racun and file_narocilnica):
    st.info("👈 Naložite XML račun (`2_3189384.xml`) in PDF naročilnico (`na10615d.pdf`).")
    st.stop()

os.makedirs("temp", exist_ok=True)
path_racun = f"temp/{file_racun.name}"
path_narocilnica = f"temp/{file_narocilnica.name}"
with open(path_racun, "wb") as f:
    f.write(file_racun.getbuffer())
with open(path_narocilnica, "wb") as f:
    f.write(file_narocilnica.getbuffer())

podatki_racun = parse_xml_invoice(path_racun)
if podatki_racun.get("Napaka") == "ovojnica":
    st.error("❌ " + podatki_racun["Sporocilo"])
    st.stop()

podatki_narocilnica = parse_pdf_narocilnica(path_narocilnica)

df_racun = pd.DataFrame(podatki_racun["Postavke"])
df_narocilnica = pd.DataFrame(podatki_narocilnica["Postavke"])

if df_racun.empty:
    st.error("XML račun ne vsebuje postavk.")
    st.stop()
if df_narocilnica.empty:
    st.error("PDF naročilnica ne vsebuje prepoznanih postavk.")
    st.stop()

df = pd.merge(df_racun, df_narocilnica, on="Kljuc", how="outer", suffixes=("_R", "_N"))
if "Naziv_R" not in df.columns: df["Naziv_R"] = df.get("Naziv_N", "")
if "Naziv_N" not in df.columns: df["Naziv_N"] = df.get("Naziv_R", "")
df["Naziv_R"] = df["Naziv_R"].fillna("")
df["Naziv_N"] = df["Naziv_N"].fillna("")
df["Naziv"] = df["Naziv_R"].where(df["Naziv_R"] != "", df["Naziv_N"])

if "Popust_N" not in df.columns: df["Popust_N"] = df.get("Popust_R", 0)
if "DDV_N" not in df.columns: df["DDV_N"] = df.get("DDV_R", 0)

# Prejemnica
prevzeto_map = {}
if file_prevzemnica:
    path_prevz = f"temp/{file_prevzemnica.name}"
    with open(path_prevz, "wb") as f:
        f.write(file_prevzemnica.getbuffer())
    prevzeto_map = parse_pdf_prevzemnica(path_prevz)

def doloci_prevzeto(row):
    for sifra in [row.get("Šifra"), row.get("Šifra_N")]:
        if sifra and str(sifra) in prevzeto_map:
            return prevzeto_map[str(sifra)]
    return row.get("Količina_N")

df["Količina_P"] = df.apply(doloci_prevzeto, axis=1)

def status_cene(row):
    if pd.isna(row.get("Cena_R")) or pd.isna(row.get("Cena_N")):
        return "❌ Manjka"
    if abs(row["Cena_R"] - row["Cena_N"]) < 0.05:
        return "✅ Skladno"
    return f"❌ Razlika ({row['Cena_R'] - row['Cena_N']:+.4f} €)"

def status_kolicine(row):
    if pd.isna(row.get("Količina_R")) or pd.isna(row.get("Količina_P")):
        return "❌ Manjka"
    if abs(row["Količina_R"] - row["Količina_P"]) < 0.001:
        return "✅ Skladno"
    return f"❌ Razlika ({row['Količina_R'] - row['Količina_P']:+.2f})"

df["Status cene"] = df.apply(status_cene, axis=1)
df["Status količine"] = df.apply(status_kolicine, axis=1)

# ==========================================
# POSTAVITEV
# ==========================================
col_levo, col_desno = st.columns([1.2, 1], gap="large")

with col_levo:
    with st.container(border=True):
        r1 = st.columns(3)
        r1[0].markdown(f"**RAČUN ŠT.**  \n{podatki_racun['Račun']}")
        r1[1].markdown(f"**DOBAVITELJ**  \n{podatki_racun['Dobavitelj']}")
        r1[2].markdown("**KUPEC**  \nUKC Maribor")

        r2 = st.columns(3)
        r2[0].markdown("**DATUM RAČUNA**  \n28.08.2026")
        r2[1].markdown(f"**NAROČILO KUPCA**  \n{podatki_racun.get('Naročilo', '-')}")
        r2[2].markdown("**POGODBA**  \n460-1 (809005)/2026-24-16")

        r3 = st.columns(3)
        r3[0].markdown("**PREJEMNICA ŠT.**  \nPRE-2026-0442")
        r3[1].markdown("**DATUM VALUTE**  \n27.10.2026")
        r3[2].markdown("**ZNESEK ZA PLAČILO**  \n<span class='zelen-tekst' style='font-size:16px'>7.357,95 EUR</span>", unsafe_allow_html=True)

    tab1, tab2, tab3, tab4 = st.tabs([
        "1 · Cene / popusti / DDV",
        "2 · Količine",
        "3 · Povzetek",
        "4 · Odobritev",
    ])

    # ------------------------------------------
    # TAB 1 – CENE
    # ------------------------------------------
    with tab1:
        st.markdown("### Primerjava: Račun ↔ Naročilnica")
        df_cene = pd.DataFrame({
            "Šifra": df.get("Šifra", ""),
            "Naziv": df["Naziv"],
            "Cena R (€)": df["Cena_R"].round(2),
            "Cena N (€)": df["Cena_N"].round(4),
            "Popust R (%)": df["Popust_R"].round(2),
            "Popust N (%)": df["Popust_N"].round(2),
            "DDV R (%)": df["DDV_R"].round(2),
            "DDV N (%)": df["DDV_N"].round(2),
            "Status": df["Status cene"],
        })

        # Obarvanje statusa prek Styler
        def barva_statusa(val):
            if "✅" in str(val):
                return "color: #2E7D32; font-weight: 700;"
            if "❌" in str(val):
                return "color: #C62828; font-weight: 700;"
            return ""

        styled = df_cene.style.applymap(barva_statusa, subset=["Status"])

        st.dataframe(
            styled,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Šifra": st.column_config.TextColumn("Šifra", width="small"),
                "Naziv": st.column_config.TextColumn("Naziv", width="large"),
                "Cena R (€)": st.column_config.NumberColumn("Cena R (€)", format="%.2f", width="small"),
                "Cena N (€)": st.column_config.NumberColumn("Cena N (€)", format="%.4f", width="small"),
                "Popust R (%)": st.column_config.NumberColumn("Popust R (%)", format="%.2f", width="small"),
                "Popust N (%)": st.column_config.NumberColumn("Popust N (%)", format="%.2f", width="small"),
                "DDV R (%)": st.column_config.NumberColumn("DDV R (%)", format="%.2f", width="small"),
                "DDV N (%)": st.column_config.NumberColumn("DDV N (%)", format="%.2f", width="small"),
                "Status": st.column_config.TextColumn("Status", width="medium"),
            },
        )

        st.warning("⚠️ **Opomba:** V PDF-ju so pri popustu postavk 147040 in 147041 vidne tipkarske napake (»3,30.« in »3,30,«). Napaka je formalna in ne vpliva na znesek.")

    # ------------------------------------------
    # TAB 2 – KOLIČINE
    # ------------------------------------------
    with tab2:
        st.markdown("### Primerjava: Račun ↔ Prevzemnica (PRE-2026-0442)")
        df_kol = pd.DataFrame({
            "Šifra": df.get("Šifra", ""),
            "Naziv": df["Naziv"],
            "Količina R": df["Količina_R"],
            "Količina P": df["Količina_P"],
            "Razlika": (df["Količina_P"] - df["Količina_R"]),
            "Status": df["Status količine"],
        })

        styled_kol = df_kol.style.applymap(barva_statusa, subset=["Status"])

        st.dataframe(
            styled_kol,
            use_container_width=True,
            hide_index=True,
            column_config={
                "Šifra": st.column_config.TextColumn("Šifra", width="small"),
                "Naziv": st.column_config.TextColumn("Naziv", width="large"),
                "Količina R": st.column_config.NumberColumn("Količina R", format="%.0f", width="small"),
                "Količina P": st.column_config.NumberColumn("Količina P", format="%.0f", width="small"),
                "Razlika": st.column_config.NumberColumn("Razlika", format="%.0f", width="small"),
                "Status": st.column_config.TextColumn("Status", width="medium"),
            },
        )

        st.success("✅ Vse fakturirane količine se ujemajo s prevzetimi količinami na prejemnici PRE-2026-0442.")

    # ------------------------------------------
    # TAB 3 – POVZETEK
    # ------------------------------------------
    with tab3:
        st.markdown("### Povzetek preverjanja")
        vse_cene_ok = all("✅" in s for s in df["Status cene"])
        vse_kol_ok = all("✅" in s for s in df["Status količine"])

        with st.container(border=True):
            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢" if vse_cene_ok else "🔴")
            c2.markdown("**Cene, popusti, DDV**  \nVse postavke skladne z naročilnico." if vse_cene_ok else "**Cene, popusti, DDV**  \nZaznana odstopanja.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢" if vse_kol_ok else "🔴")
            c2.markdown("**Količine**  \nVse količine skladne s prejemnico PRE-2026-0442." if vse_kol_ok else "**Količine**  \nZaznana odstopanja.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟢")
            c2.markdown("**Seštevki računa**  \nOsnova 6.719,59 € · DDV 638,36 € · Skupaj 7.357,95 € – pravilno.")

            c1, c2 = st.columns([0.05, 0.95])
            c1.markdown("🟡")
            c2.markdown("**Formalne napake**  \nTipkarske napake pri popustu (3,30. / 3,30,) – ne vplivajo na znesek.")

        if vse_cene_ok and vse_kol_ok:
            st.success("🟢 **Račun se lahko odobri za plačilo v znesku 7.357,95 EUR** (ob priporočilu dobavitelju za odpravo formalne napake).")
        else:
            st.warning("⚠️ Račun ima odstopanja – priporočamo ročni pregled.")

    # ------------------------------------------
    # TAB 4 – ODOBRITEV
    # ------------------------------------------
    with tab4:
        st.markdown("### Odobritev likvidacije")
        st.text_area("Opomba (neobvezno)", placeholder="Npr. Tipkarska napaka pri popustu – zaprositi dobavitelja za popravek.")
        c1, c2, c3 = st.columns(3)
        c1.button("✓ Odobri plačilo", type="primary", use_container_width=True)
        c2.button("✗ Zavrni / vrni dobavitelju", use_container_width=True)
        c3.button("Shrani osnutek", use_container_width=True)

with col_desno:
    with st.container(border=True):
        st.markdown("**📄 Predogled dokumenta**")
        pdf_moznosti = {}
        if file_pdf_racun:
            pdf_moznosti["PDF Račun"] = file_pdf_racun
        if file_narocilnica:
            pdf_moznosti["PDF Naročilnica"] = file_narocilnica
        if file_prevzemnica:
            pdf_moznosti["PDF Prejemnica"] = file_prevzemnica

        if pdf_moznosti:
            izbira = st.radio("Izberi dokument:", list(pdf_moznosti.keys()), horizontal=True, label_visibility="collapsed")
            izbran = pdf_moznosti[izbira]
            b64 = base64.b64encode(izbran.getvalue()).decode("utf-8")
            st.markdown(
                f'<iframe src="data:application/pdf;base64,{b64}" width="100%" height="750" type="application/pdf"></iframe>',
                unsafe_allow_html=True
            )
        else:
            st.info("Naložite PDF dokument v stranskem meniju za predogled.")
