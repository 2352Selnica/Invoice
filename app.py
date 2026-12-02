import streamlit as st
import pandas as pd
from matcher import three_way_match
from parsers import parse_uploaded_file

st.set_page_config(page_title="Three-Way Match", layout="wide", page_icon="🧾")

# ---------------- CSS ----------------
st.markdown("""
<style>
.badge { display:inline-block; padding:2px 8px; border-radius:10px; font-size:11px; font-weight:600; }
.badge-po   { background:#e3eefc; color:#1b64c8; }
.badge-gr   { background:#e6f6e6; color:#2e7d32; }
.badge-inv  { background:#fff4d6; color:#a57500; }
.card { border:1px solid #e0e4ea; border-radius:10px; padding:14px 18px; background:white; }
.card h4 { margin:0 0 6px 0; font-size:13px; color:#555; }
.card .val { font-size:22px; font-weight:700; }
.status-ok  { background:#e6f6e6; color:#2e7d32; padding:3px 10px; border-radius:12px; font-size:12px; }
.status-warn{ background:#fff4d6; color:#a57500; padding:3px 10px; border-radius:12px; font-size:12px; }
.status-err { background:#fde8e8; color:#b42318; padding:3px 10px; border-radius:12px; font-size:12px; }
</style>
""", unsafe_allow_html=True)

# ---------------- INICIALIZACIJA STANJA ----------------
if 'narocilnica' not in st.session_state:
    st.session_state.narocilnica = None
if 'prevzemnica' not in st.session_state:
    st.session_state.prevzemnica = None
if 'racun' not in st.session_state:
    st.session_state.racun = None

st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

# ---------------- ZAVIHKI ZA NALAGANJE ----------------
with st.expander("📁 Nalaganje in urejanje dokumentov", expanded=(st.session_state.racun is None)):
    st.info("Naložite dokumente (CSV, Excel ali PDF). Za testiranje lahko uporabite spodnje gumbe za nalaganje vzorčnih podatkov. **Opozorilo:** Ekstrakcija iz PDF-jev je heuristična in lahko zahteva ročni popravek v tabeli spodaj.")
    
    col1, col2, col3 = st.columns(3)
    
    with col1:
        st.markdown("**1. Naročilnica**")
        file_nar = st.file_uploader("Naloži naročilnico", type=["csv", "xlsx", "pdf"], key="up_nar")
        if file_nar:
            st.session_state.narocilnica = parse_uploaded_file(file_nar, doc_type="narocilnica")
        if st.button("Uporabi vzorec naročilnice"):
            from sample_data import NAROCILNICA
            st.session_state.narocilnica = NAROCILNICA
            
    with col2:
        st.markdown("**2. Prevzemnica**")
        file_prev = st.file_uploader("Naloži prevzemnico", type=["csv", "xlsx", "pdf"], key="up_prev")
        if file_prev:
            st.session_state.prevzemnica = parse_uploaded_file(file_prev, doc_type="prevzemnica")
        if st.button("Uporabi vzorec prevzemnice"):
            from sample_data import PREVZEMNICA
            st.session_state.prevzemnica = PREVZEMNICA
            
    with col3:
        st.markdown("**3. Račun**")
        file_rac = st.file_uploader("Naloži račun", type=["csv", "xlsx", "pdf"], key="up_rac")
        if file_rac:
            st.session_state.racun = parse_uploaded_file(file_rac, doc_type="racun")
        if st.button("Uporabi vzorec računa"):
            from sample_data import RACUN
            st.session_state.racun = RACUN

    # --- Urejanje naloženih podatkov ---
    if st.session_state.narocilnica or st.session_state.racun:
        st.markdown("---")
        st.markdown("#### ✏️ Ročno urejanje podatkov")
        
        if st.session_state.narocilnica:
            st.write("**Urejanje Naročilnice**")
            df_nar = pd.DataFrame(st.session_state.narocilnica["postavke"])
            edited_nar = st.data_editor(df_nar, num_rows="dynamic", key="edit_nar")
            st.session_state.narocilnica["postavke"] = edited_nar.to_dict("records")
            
        if st.session_state.racun:
            st.write("**Urejanje Računa**")
            df_rac = pd.DataFrame(st.session_state.racun["postavke"])
            edited_rac = st.data_editor(df_rac, num_rows="dynamic", key="edit_rac")
            st.session_state.racun["postavke"] = edited_rac.to_dict("records")

# ---------------- GLAVNI PRIKAZ ----------------
if st.session_state.racun and st.session_state.narocilnica and st.session_state.prevzemnica:
    nar = st.session_state.narocilnica
    prev = st.session_state.prevzemnica
    rac = st.session_state.racun

    # Info čipi
    chip_cols = st.columns([1.2, 1.2, 1.2, 1.2, 1.2, 1.6])
    chips = [
        ("Naročilo", nar.get("st_dokumenta", "-")),
        ("Prevzemnica", prev.get("st_dokumenta", "-")),
        ("Račun", rac.get("st_dokumenta", "-")),
        ("Dobavitelj", nar.get("dobavitelj", "-")),
        ("Kupec", nar.get("kupec", "-")),
    ]
    for c, (label, val) in zip(chip_cols, chips):
        c.markdown(f"<div style='background:#f1f3f6;border-radius:18px;padding:6px 12px;font-size:12px;'><b>{label}:</b> {val}</div>", unsafe_allow_html=True)

    st.markdown("---")
    
    # 3 Kartice
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f"<div class='card'><h4>Naročilnica <span class='badge badge-po'>PO</span></h4><div style='font-weight:700'>{nar.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Naročilo</div><div class='val'>{nar.get('znesek_brez_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='card'><h4>Prevzemnica <span class='badge badge-gr'>GR</span></h4><div style='font-weight:700'>{prev.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Prejeto</div><div class='val'>{nar.get('znesek_brez_ddv', 0) * 0.985:,.2f} EUR</div></div>", unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='card'><h4>Račun dobavitelja <span class='badge badge-inv'>INV</span></h4><div style='font-weight:700'>{rac.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Za plačilo</div><div class='val'>{rac.get('znesek_z_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)

    # Rezultat
    result = three_way_match(nar, prev, rac)
    rows = []
    for r in result["postavke"]:
        n = r["narocilo"] or {}
        p = r["prevzem"] or {}
        rp = r["racun"]
        
        # Izračun razlike v ceni
        cena_nar = n.get("cena", 0)
        cena_rac = rp.get("cena", 0)
        razlika_cene = cena_rac - cena_nar
        
        rows.append({
            "POZ": rp.get("poz", "-"),
            "OPIS": f"{n.get('naziv','?')} / {rp.get('naziv', '?')}",
            "NAROČENO": f"{n.get('kolicina','-')} {n.get('em','')}",
            "PREVZETO": f"{p.get('kolicina','-')} {p.get('em','')}",
            "RAČUN": f"{rp.get('kolicina','-')} {rp.get('em','')}",
            "CENA NAROČILA": f"{cena_nar:.2f} €",
            "CENA RAČUNA": f"{cena_rac:.2f} €",
            "RAZLIKA CENE": f"{razlika_cene:+.2f} €",
            "STATUS": r["status"],
        })

    df = pd.DataFrame(rows)
    
    def color_status(s):
        if s == "ujemanje": return "background-color:#e6f6e6;color:#2e7d32;font-weight:600;"
        if s in ["manjka_na_racunu", "odstopanje_kolicine", "napaka"]: return "background-color:#fde8e8;color:#b42318;font-weight:600;"
        if s == "poimenovanje": return "background-color:#fff4d6;color:#a57500;font-weight:600;"
        return ""

    label_map = {"ujemanje": "✓ Ujemanje", "manjka_na_racunu": "✗ Manjka na računu", "odstopanje_kolicine": "✗ Odstopanje v količini", "poimenovanje": "⚠ Poimenovanje / Pakiranje", "napaka": "✗ Napaka"}
    df["STATUS"] = df["STATUS"].map(label_map)

    # Uporaba .map namesto .applymap (za novejši pandas)
    styled = df.style.map(lambda v: color_status({v2: k for k, v2 in label_map.items()}.get(v, "")), subset=["STATUS"])
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # Opozorilo
    st.markdown(f"<div style='background:#fff4d6;border-left:4px solid #d69e00;padding:10px 14px;border-radius:6px;margin-top:10px;font-size:13px;'>⚠️ <b>Skupna razlika med naročilom in računom:</b> {result.get('skupna_razlika_eur', 0):+,.2f} EUR.</div>", unsafe_allow_html=True)

    # Gumbi
    b1, b2, b3 = st.columns([1, 1, 1])
    with b1:
        csv = df.to_csv(index=False).encode('utf-8')
        st.download_button("📤 Izvozi poročilo (CSV)", csv, "porocilo_ujemanja.csv", "text/csv", use_container_width=True)
    b2.button("✗ Zavrni / V reševanje", use_container_width=True)
    b3.button("✓ Potrdi račun za plačilo", type="primary", use_container_width=True)

else:
    st.info("Prosimo, naložite vse tri dokumente zgoraj, da se prikaže primerjava.")
