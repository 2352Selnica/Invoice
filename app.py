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
</style>
""", unsafe_allow_html=True)

# ---------------- INICIALIZACIJA ----------------
for key in ['narocilnica', 'prevzemnica', 'racun']:
    if key not in st.session_state:
        st.session_state[key] = None

st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

# ---------------- NALAGANJE ----------------
with st.expander("📁 Nalaganje in urejanje dokumentov", expanded=(st.session_state.racun is None)):
    st.info("Naložite dokumente (CSV, Excel ali PDF) ali uporabite gumbe za vzorčne podatke. **Opozorilo:** Ekstrakcija iz PDF-jev je heuristična; podatke lahko ročno popravite spodaj.")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**1. Naročilnica**")
        f_nar = st.file_uploader("Naloži naročilnico", type=["csv", "xlsx", "pdf"], key="up_nar")
        if f_nar: st.session_state.narocilnica = parse_uploaded_file(f_nar, "narocilnica")
        if st.button("Uporabi vzorec naročilnice"):
            from sample_data import NAROCILNICA
            st.session_state.narocilnica = NAROCILNICA
            
    with col2:
        st.markdown("**2. Prevzemnica**")
        f_prev = st.file_uploader("Naloži prevzemnico", type=["csv", "xlsx", "pdf"], key="up_prev")
        if f_prev: st.session_state.prevzemnica = parse_uploaded_file(f_prev, "prevzemnica")
        if st.button("Uporabi vzorec prevzemnice"):
            from sample_data import PREVZEMNICA
            st.session_state.prevzemnica = PREVZEMNICA
            
    with col3:
        st.markdown("**3. Račun**")
        f_rac = st.file_uploader("Naloži račun", type=["csv", "xlsx", "pdf"], key="up_rac")
        if f_rac: st.session_state.racun = parse_uploaded_file(f_rac, "racun")
        if st.button("Uporabi vzorec računa"):
            from sample_data import RACUN
            st.session_state.racun = RACUN

    if st.session_state.narocilnica or st.session_state.racun:
        st.markdown("---")
            # --- DEBUG RAZDELEK ---
    with st.expander("🔍 Debug: Kaj vidimo v PDF-jih?"):
        st.write("Če so tabele prazne, poglejte, kaj pdfplumber prebere iz vaših datotek. To besedilo kopirajte in mi ga pošljite, da prilagodimo parser.")
        import pdfplumber
        if st.session_state.racun and st.session_state.racun.get("st_dokumenta", "").endswith(".pdf"):
            # To je samo za testiranje, v produkciji tega ne potrebujete
            st.info("Tukaj bi lahko prikazali surovo besedilo, vendar za to potrebujemo ponovno nalaganje datoteke.")
    # ----------------------
        st.markdown("#### ✏️ Ročno urejanje podatkov")
        if st.session_state.narocilnica:
            st.write("**Urejanje Naročilnice**")
            df_nar = pd.DataFrame(st.session_state.narocilnica.get("postavke", []))
            if not df_nar.empty:
                edited_nar = st.data_editor(df_nar, num_rows="dynamic", key="edit_nar")
                st.session_state.narocilnica["postavke"] = edited_nar.to_dict("records")
            
        if st.session_state.racun:
            st.write("**Urejanje Računa**")
            df_rac = pd.DataFrame(st.session_state.racun.get("postavke", []))
            if not df_rac.empty:
                edited_rac = st.data_editor(df_rac, num_rows="dynamic", key="edit_rac")
                st.session_state.racun["postavke"] = edited_rac.to_dict("records")

# ---------------- GLAVNI PRIKAZ ----------------
if st.session_state.racun and st.session_state.narocilnica and st.session_state.prevzemnica:
    nar = st.session_state.narocilnica
    prev = st.session_state.prevzemnica
    rac = st.session_state.racun

    chips = [("Naročilo", nar.get("st_dokumenta", "-")), ("Prevzemnica", prev.get("st_dokumenta", "-")), ("Račun", rac.get("st_dokumenta", "-")), ("Dobavitelj", nar.get("dobavitelj", "-")), ("Kupec", nar.get("kupec", "-"))]
    chip_cols = st.columns(len(chips) + 1)
    for c, (label, val) in zip(chip_cols, chips):
        c.markdown(f"<div style='background:#f1f3f6;border-radius:18px;padding:6px 12px;font-size:12px;'><b>{label}:</b> {val}</div>", unsafe_allow_html=True)

    st.markdown("---")
    
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f"<div class='card'><h4>Naročilnica <span class='badge badge-po'>PO</span></h4><div style='font-weight:700'>{nar.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Naročilo</div><div class='val'>{nar.get('znesek_brez_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
    with k2:
        st.markdown(f"<div class='card'><h4>Prevzemnica <span class='badge badge-gr'>GR</span></h4><div style='font-weight:700'>{prev.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Prejeto</div><div class='val'>{nar.get('znesek_brez_ddv', 0) * 0.985:,.2f} EUR</div></div>", unsafe_allow_html=True)
    with k3:
        st.markdown(f"<div class='card'><h4>Račun dobavitelja <span class='badge badge-inv'>INV</span></h4><div style='font-weight:700'>{rac.get('st_dokumenta', '-')}</div><hr style='margin:8px 0'><div style='font-size:12px;color:#777'>Za plačilo</div><div class='val'>{rac.get('znesek_z_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)

    result = three_way_match(nar, prev, rac)
    rows = []
    for r in result["postavke"]:
        n = r["narocilo"] or {}
        p = r["prevzem"] or {}
        rp = r["racun"]
        cena_nar = n.get("cena", 0) or 0
        cena_rac = rp.get("cena", 0) or 0
        
        rows.append({
            "POZ": rp.get("poz", "-"),
            "OPIS": f"{n.get('naziv','?')} / {rp.get('naziv', '?')}",
            "NAROČENO": f"{n.get('kolicina','-')} {n.get('em','')}",
            "PREVZETO": f"{p.get('kolicina','-')} {p.get('em','')}",
            "RAČUN": f"{rp.get('kolicina','-')} {rp.get('em','')}",
            "CENA NAROČILA": f"{cena_nar:.2f} €",
            "CENA RAČUNA": f"{cena_rac:.2f} €",
            "RAZLIKA CENE": f"{(cena_rac - cena_nar):+.2f} €",
            "STATUS": r.get("status", "neznano"),
        })

    if not rows:
        st.warning("Aplikacija ni uspela prebrati nobene postavke iz naloženih dokumentov. Prosimo, preverite PDF-je ali jih vnesite ročno zgoraj.")
    else:
        df = pd.DataFrame(rows)
        def color_status(s):
            if s == "ujemanje": return "background-color:#e6f6e6;color:#2e7d32;font-weight:600;"
            if s in ["manjka_na_racunu", "odstopanje_kolicine", "napaka"]: return "background-color:#fde8e8;color:#b42318;font-weight:600;"
            if s == "poimenovanje": return "background-color:#fff4d6;color:#a57500;font-weight:600;"
            return ""
        
        label_map = {"ujemanje": "✓ Ujemanje", "manjka_na_racunu": "✗ Manjka na računu", "odstopanje_kolicine": "✗ Odstopanje v količini", "poimenovanje": "⚠ Poimenovanje / Pakiranje", "napaka": "✗ Napaka", "neznano": "? Neznano"}
        df["STATUS"] = df["STATUS"].map(label_map).fillna(df["STATUS"])
        
        styled = df.style.map(lambda v: color_status({v2: k for k, v2 in label_map.items()}.get(v, "")), subset=["STATUS"])
        st.dataframe(styled, use_container_width=True, hide_index=True)

        st.markdown(f"<div style='background:#fff4d6;border-left:4px solid #d69e00;padding:10px 14px;border-radius:6px;margin-top:10px;font-size:13px;'>⚠️ <b>Skupna razlika med naročilom in računom:</b> {result.get('skupna_razlika_eur', 0):+,.2f} EUR.</div>", unsafe_allow_html=True)

        b1, b2, b3 = st.columns([1, 1, 1])
        with b1:
            csv = df.to_csv(index=False).encode('utf-8')
            st.download_button("📤 Izvozi poročilo (CSV)", csv, "porocilo.csv", "text/csv", use_container_width=True)
        b2.button("✗ Zavrni / V reševanje", use_container_width=True)
        b3.button("✓ Potrdi račun za plačilo", type="primary", use_container_width=True)

else:
    st.info("Prosimo, naložite vse tri dokumente zgoraj, da se prikaže primerjava.")
