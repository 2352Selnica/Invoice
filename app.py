import streamlit as st
import pandas as pd
from matcher import three_way_match
from parsers import parse_pasted_text, parse_uploaded_file
import base64

st.set_page_config(page_title="Three-Way Match", layout="wide", page_icon="🧾")

st.markdown("""
<style>
.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:600; }
.badge-po { background:#e3eefc; color:#1b64c8; } .badge-gr { background:#e6f6e6; color:#2e7d32; } .badge-inv { background:#fff4d6; color:#a57500; }
.card { border:1px solid #e0e4ea; border-radius:10px; padding:14px 18px; background:white; }
</style>
""", unsafe_allow_html=True)

# ---------------- VARNOSTNA INICIALIZACIJA STANJA ----------------
if 'narocilnica' not in st.session_state: st.session_state.narocilnica = None
if 'prevzemnica' not in st.session_state: st.session_state.prevzemnica = None
if 'racun' not in st.session_state: st.session_state.racun = None
if 'pdf_bytes' not in st.session_state: st.session_state.pdf_bytes = None

if 'mapping' not in st.session_state:
    from sample_data import DEFAULT_MAPPING
    st.session_state.mapping = DEFAULT_MAPPING
if 'packaging' not in st.session_state:
    from sample_data import DEFAULT_PACKAGING
    st.session_state.packaging = DEFAULT_PACKAGING

if 'mapping_df' not in st.session_state:
    st.session_state.mapping_df = pd.DataFrame(list(st.session_state.mapping.items()), columns=["Šifra dobavitelja", "Šifra naročnika"])
if 'packaging_df' not in st.session_state:
    st.session_state.packaging_df = pd.DataFrame(list(st.session_state.packaging.items()), columns=["Šifra dobavitelja", "Faktor"])

st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

# ---------------- ZAVIHKI ----------------
tab1, tab2, tab3, tab4 = st.tabs(["📄 Nalaganje in urejanje", "🔗 Uparjanje šifer (Mapping)", "📦 Pravila pakiranja", "📊 Rezultati"])

with tab1:
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("**1. Naročilnica**")
        paste_nar = st.text_area("Prilepite podatke iz ERP-ja", height=150, key="text_nar")
        if st.button("Uvozi naročilnico", key="btn_nar"):
            st.session_state.narocilnica = parse_pasted_text(paste_nar, "narocilnica")
            st.success("Naročilnica uvožena!")
            
    with col2:
        st.markdown("**2. Prevzemnica**")
        paste_prev = st.text_area("Prilepite podatke", height=150, key="text_prev")
        if st.button("Uvozi prevzemnico", key="btn_prev"):
            st.session_state.prevzemnica = parse_pasted_text(paste_prev, "prevzemnica")
            st.success("Prevzemnica uvožena!")
            
    with col3:
        st.markdown("**3. Račun**")
        uploaded_pdf = st.file_uploader("Naloži PDF računa", type=["pdf"], key="file_rac")
        if uploaded_pdf:
            st.session_state.pdf_bytes = uploaded_pdf.getvalue()
            st.session_state.racun = parse_uploaded_file(uploaded_pdf, "racun")
            st.success("Račun uspešno prebran iz PDF-ja!")
            
        paste_rac = st.text_area("ALI prilepite podatke", height=100, key="text_rac")
        if st.button("Uvozi račun iz besedila", key="btn_rac"):
            st.session_state.racun = parse_pasted_text(paste_rac, "racun")
            st.success("Račun uvožen!")

    st.markdown("---")
    if st.button("📊 IZRAČUNAJ UJEMANJE (Pojdi na rezultate)", type="primary", use_container_width=True):
        # Preklop na zavihek z rezultati ni neposredno podprt, zato samo prikažemo sporočilo
        st.info("Podatki so pripravljeni. Kliknite na zavihek **📊 Rezultati** zgoraj, da vidite primerjavo.")

with tab2:
    st.markdown("#### Uparjanje šifrantov (Dobavitelj -> Naročnik)")
    edited_mapping = st.data_editor(st.session_state.mapping_df, num_rows="dynamic", use_container_width=True, key="editor_mapping")
    
    if "Šifra dobavitelja" in edited_mapping.columns and "Šifra naročnika" in edited_mapping.columns:
        st.session_state.mapping = dict(zip(
            edited_mapping["Šifra dobavitelja"].astype(str), 
            edited_mapping["Šifra naročnika"].astype(str)
        ))

with tab3:
    st.markdown("#### Pravila pakiranja")
    edited_packaging = st.data_editor(st.session_state.packaging_df, num_rows="dynamic", use_container_width=True, key="editor_packaging")
    
    if "Šifra dobavitelja" in edited_packaging.columns and "Faktor" in edited_packaging.columns:
        try:
            faktors = pd.to_numeric(edited_packaging["Faktor"], errors='coerce').fillna(1.0)
            st.session_state.packaging = dict(zip(
                edited_packaging["Šifra dobavitelja"].astype(str), 
                faktors
            ))
        except:
            pass

with tab4:
    if st.session_state.racun and st.session_state.narocilnica and st.session_state.prevzemnica:
        nar = st.session_state.narocilnica
        prev = st.session_state.prevzemnica
        rac = st.session_state.racun

        left_col, right_col = st.columns([2, 1])
        
        with left_col:
            k1, k2, k3 = st.columns(3)
            with k1: st.markdown(f"<div class='card'><h4>Naročilnica <span class='badge badge-po'>PO</span></h4><b>{nar.get('st_dokumenta', '-')}</b><hr><div class='val'>{nar.get('znesek_brez_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k2: st.markdown(f"<div class='card'><h4>Prevzemnica <span class='badge badge-gr'>GR</span></h4><b>{prev.get('st_dokumenta', '-')}</b><hr><div class='val'>{nar.get('znesek_brez_ddv', 0) * 0.985:,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k3: st.markdown(f"<div class='card'><h4>Račun <span class='badge badge-inv'>INV</span></h4><b>{rac.get('st_dokumenta', '-')}</b><hr><div class='val'>{rac.get('znesek_z_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
            
            st.markdown("---")
            
            result = three_way_match(nar, prev, rac, st.session_state.mapping, st.session_state.packaging)
            
            rows = []
            for r in result["postavke"]:
                n = r["narocilo"] or {}
                p = r["prevzem"] or {}
                rp = r["racun"]
                cena_nar = n.get("cena", 0) or 0
                cena_rac = rp.get("cena", 0) or 0
                
                kolicina_rac = rp.get('kolicina', '-')
                if rp.get('kolicina_osnovna') and rp.get('kolicina_osnovna') != rp.get('kolicina'):
                     kolicina_rac = f"{rp.get('kolicina')} (={rp.get('kolicina_osnovna')} KOS)"
                
                rows.append({
                    "POZ": rp.get("poz", "-"), 
                    "OPIS": f"{n.get('naziv','?')} / {rp.get('naziv', '?')}",
                    "NAROČENO": f"{n.get('kolicina','-')} {n.get('em','')}", 
                    "PREVZETO": f"{p.get('kolicina','-')} {p.get('em','')}",
                    "RAČUN": f"{kolicina_rac} {rp.get('em','')}",
                    "CENA NAR.": f"{cena_nar:.2f} €", 
                    "CENA RAČ.": f"{cena_rac:.2f} €", 
                    "RAZLIKA": f"{(cena_rac - cena_nar):+.2f} €",
                    "STATUS": r.get("status", "neznano"),
                })
                
            if not rows:
                st.warning("Ni podatkov za prikaz. Preverite, ali ste uspešno uvozili vse tri dokumente.")
            else:
                df = pd.DataFrame(rows)
                label_map = {"ujemanje": "✓ Ujemanje", "manjka_na_racunu": "✗ Manjka na računu", "odstopanje_kolicine": "✗ Odstopanje v količini", "poimenovanje": "⚠ Poimenovanje / Pakiranje", "napaka": "✗ Napaka"}
                df["STATUS"] = df["STATUS"].map(label_map).fillna(df["STATUS"])
                st.dataframe(df, use_container_width=True, hide_index=True)
                
                b1, b2, b3 = st.columns(3)
                with b1: st.download_button("📤 Izvozi CSV", df.to_csv(index=False).encode('utf-8'), "porocilo.csv", "text/csv", use_container_width=True)
                b2.button("✗ Zavrni", use_container_width=True)
                b3.button("✓ Potrdi", type="primary", use_container_width=True)

        with right_col:
            st.markdown("#### Predogled PDF računa")
            if st.session_state.pdf_bytes:
                base64_pdf = base64.b64encode(st.session_state.pdf_bytes).decode('utf-8')
                pdf_display = f'<iframe src="data:application/pdf;base64,{base64_pdf}" width="100%" height="800" type="application/pdf"></iframe>'
                st.markdown(pdf_display, unsafe_allow_html=True)
            else:
                st.info("PDF ni bil naložen (uporabljen je ročni vnos).")
    else:
        st.info("Prosimo, uvozite vse tri dokumente v zavihku 'Nalaganje in urejanje'.")
