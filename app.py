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

# Inicializacija stanja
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

st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

tab1, tab2, tab3, tab4 = st.tabs(["📄 Nalaganje in urejanje", "🔗 Uparjanje šifer (Mapping)", "📦 Pravila pakiranja", "📊 Rezultati"])

with tab1:
    # --- GUMB ZA HITRI TEST ---
    st.info("Namesto ročnega kopiranja lahko kliknete spodnji gumb, da naložite testne podatke.")
    if st.button("⚡ Naloži testne podatke (za preizkus)"):
        from sample_data import NAROCILNICA, PREVZEMNICA, RACUN
        st.session_state.narocilnica = NAROCILNICA
        st.session_state.prevzemnica = PREVZEMNICA
        st.session_state.racun = RACUN
        st.success("Testni podatki so naloženi! Pojdite na zavihek 'Rezultati'.")
    
    st.markdown("---")
    
    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("**1. Naročilnica**")
        paste_nar = st.text_area("Prilepite podatke", height=150, key="text_nar")
        if st.button("Uvozi naročilnico"):
            st.session_state.narocilnica = parse_pasted_text(paste_nar, "narocilnica")
            st.success("Naročilnica uvožena!")
            
    with col2:
        st.markdown("**2. Prevzemnica**")
        paste_prev = st.text_area("Prilepite podatke", height=150, key="text_prev")
        if st.button("Uvozi prevzemnico"):
            st.session_state.prevzemnica = parse_pasted_text(paste_prev, "prevzemnica")
            st.success("Prevzemnica uvožena!")
            
    with col3:
        st.markdown("**3. Račun**")
        uploaded_pdf = st.file_uploader("Naloži PDF računa", type=["pdf"], key="file_rac")
        if uploaded_pdf:
            st.session_state.pdf_bytes = uploaded_pdf.getvalue()
            st.session_state.racun = parse_uploaded_file(uploaded_pdf, "racun")
            st.success("Račun uspešno prebran!")
            
        paste_rac = st.text_area("ALI prilepite podatke", height=100, key="text_rac")
        if st.button("Uvozi račun iz besedila"):
            st.session_state.racun = parse_pasted_text(paste_rac, "racun")
            st.success("Račun uvožen!")

with tab2:
    st.markdown("#### Uparjanje šifrantov")
    mapping_df = pd.DataFrame(list(st.session_state.mapping.items()), columns=["Šifra dobavitelja", "Šifra naročnika"])
    edited_mapping = st.data_editor(mapping_df, num_rows="dynamic", use_container_width=True)
    if "Šifra dobavitelja" in edited_mapping.columns and "Šifra naročnika" in edited_mapping.columns:
        st.session_state.mapping = dict(zip(edited_mapping["Šifra dobavitelja"].astype(str), edited_mapping["Šifra naročnika"].astype(str)))

with tab3:
    st.markdown("#### Pravila pakiranja")
    packaging_df = pd.DataFrame(list(st.session_state.packaging.items()), columns=["Šifra dobavitelja", "Faktor"])
    edited_packaging = st.data_editor(packaging_df, num_rows="dynamic", use_container_width=True)
    if "Šifra dobavitelja" in edited_packaging.columns and "Faktor" in edited_packaging.columns:
        try:
            faktors = pd.to_numeric(edited_packaging["Faktor"], errors='coerce').fillna(1.0)
            st.session_state.packaging = dict(zip(edited_packaging["Šifra dobavitelja"].astype(str), faktors))
        except: pass

with tab4:
    if st.session_state.racun and st.session_state.narocilnica and st.session_state.prevzemnica:
        nar = st.session_state.narocilnica
        prev = st.session_state.prevzemnica
        rac = st.session_state.racun

        left_col, right_col = st.columns([2, 1])
        
        with left_col:
            k1, k2, k3 = st.columns(3)
            with k1: st.markdown(f"<div class='card'><h4>Naročilnica</h4><b>{nar.get('st_dokumenta', '-')}</b><hr><div class='val'>{nar.get('znesek_brez_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k2: st.markdown(f"<div class='card'><h4>Prevzemnica</h4><b>{prev.get('st_dokumenta', '-')}</b><hr><div class='val'>{prev.get('znesek_brez_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k3: st.markdown(f"<div class='card'><h4>Račun</h4><b>{rac.get('st_dokumenta', '-')}</b><hr><div class='val'>{rac.get('znesek_z_ddv', 0):,.2f} EUR</div></div>", unsafe_allow_html=True)
            
            st.markdown("---")
            st.markdown("#### Vizualna primerjava po vaši logiki (Cena: NAR, Količina: PRE)")
            
            # Pripravimo slovarje, kjer je ključ KATALOŠKA ŠTEVILKA
            nar_map = {str(p.get('sifra')): p for p in nar.get('postavke', [])}
            prev_map = {str(p.get('sifra')): p for p in prev.get('postavke', [])}
            rac_map = {str(p.get('sifra')): p for p in rac.get('postavke', [])}
            
            # Združimo vse kataloške številke
            vse_sifre = sorted(set(list(nar_map.keys()) + list(prev_map.keys()) + list(rac_map.keys())))
            
            primerjava_rows = []
            
            for sifra in vse_sifre:
                n = nar_map.get(sifra, {})
                p = prev_map.get(sifra, {})
                r = rac_map.get(sifra, {})
                
                # Pravila, ki ste jih določili:
                naziv = r.get('naziv') or n.get('naziv') or p.get('naziv') or '-'
                
                # Cena iz Naročilnice
                cena_nar = n.get('cena', '-')
                # Količina iz Prevzemnice
                kolicina_prev = p.get('kolicina', '-')
                
                # Podatki iz Računa (za primerjavo)
                cena_rac = r.get('cena', '-')
                kolicina_rac = r.get('kolicina', '-')
                
                primerjava_rows.append({
                    "Kataloška": sifra,
                    "Naziv": naziv,
                    "Količina (PRE)": kolicina_prev,
                    "Cena (NAR)": cena_nar,
                    "Količina (RAČ)": kolicina_rac,
                    "Cena (RAČ)": cena_rac
                })
                
            if primerjava_rows:
                df_primerjava = pd.DataFrame(primerjava_rows)
                
                # Barvanje neujemanj
                def highlight_mismatch(row):
                    styles = [''] * len(row)
                    # Indeksi: 2=Kol PRE, 3=Cena NAR, 4=Kol RAČ, 5=Cena RAČ
                    if str(row['Količina (PRE)']) != str(row['Količina (RAČ)']) and row['Količina (PRE)'] != '-':
                        styles[2] = 'background-color: #ffcccc'
                        styles[4] = 'background-color: #ffcccc'
                    if str(row['Cena (NAR)']) != str(row['Cena (RAČ)']) and row['Cena (NAR)'] != '-':
                        styles[3] = 'background-color: #ffcccc'
                        styles[5] = 'background-color: #ffcccc'
                    return styles

                st.dataframe(
                    df_primerjava.style.apply(highlight_mismatch, axis=1),
                    use_container_width=True,
                    hide_index=True
                )
                st.caption("Rdeče obarvane celice kažejo na neujemanje med dokumenti.")
            else:
                st.warning("Ni podatkov za primerjavo.")

            # Tukaj se nadaljuje vaša originalna koda za three_way_match...
            result = three_way_match(nar, prev, rac, st.session_state.mapping, st.session_state.packaging)
            
            rows = []
            # ... (ostanek vaše kode) ...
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
                st.warning("Ni podatkov.")
            else:
                df = pd.DataFrame(rows)
                label_map = {"ujemanje": "✓ Ujemanje", "manjka_na_racunu": "✗ Manjka na računu", "odstopanje_kolicine": "✗ Odstopanje v količini", "poimenovanje": "⚠ Poimenovanje", "napaka": "✗ Napaka"}
                df["STATUS"] = df["STATUS"].map(label_map).fillna(df["STATUS"])
                st.dataframe(df, use_container_width=True, hide_index=True)
                
                b1, b2, b3 = st.columns(3)
                with b1: st.download_button("📤 Izvozi CSV", df.to_csv(index=False).encode('utf-8'), "porocilo.csv", "text/csv", use_container_width=True)
                b2.button("✗ Zavrni", use_container_width=True)
                b3.button("✓ Potrdi", type="primary", use_container_width=True)

        with right_col:
            st.markdown("#### Predogled PDF računa")
            if st.session_state.pdf_bytes:
                # Uporabimo vgrajeni st.pdf za boljši prikaz
                st.pdf(st.session_state.pdf_bytes)
            else:
                st.info("PDF ni bil naložen.")
    else:
        st.info("Prosimo, uvozite vse tri dokumente v zavihku 'Nalaganje in urejanje'.")
