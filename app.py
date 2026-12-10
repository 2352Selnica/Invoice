import streamlit as st
import pandas as pd
from matcher import three_way_match
from parsers import parse_pasted_text, parse_uploaded_file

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
    try:
        from sample_data import DEFAULT_MAPPING
        st.session_state.mapping = DEFAULT_MAPPING
    except ImportError:
        st.session_state.mapping = {}
if 'packaging' not in st.session_state: 
    try:
        from sample_data import DEFAULT_PACKAGING
        st.session_state.packaging = DEFAULT_PACKAGING
    except ImportError:
        st.session_state.packaging = {}

st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

tab1, tab2, tab3, tab4 = st.tabs(["📄 Nalaganje in urejanje", "🔗 Uparjanje šifer (Mapping)", "📦 Pravila pakiranja", "📊 Rezultati"])

with tab1:
    st.info("Namesto ročnega kopiranja lahko kliknete spodnji gumb, da naložite testne podatke.")
    if st.button("⚡ Naloži testne podatke (za preizkus)"):
        try:
            from sample_data import NAROCILNICA, PREVZEMNICA, RACUN
            st.session_state.narocilnica = NAROCILNICA
            st.session_state.prevzemnica = PREVZEMNICA
            st.session_state.racun = RACUN
            st.success("Testni podatki so naloženi! Pojdite na zavihek 'Rezultati'.")
        except ImportError:
            st.error("Datoteka sample_data.py ni najdena.")
    
    st.markdown("---")
    
    col1, col2, col3 = st.columns(3)
    
    # --- 1. NAROČILNICA ---
    with col1:
        st.markdown("**1. Naročilnica**")
        paste_nar = st.text_area("Prilepite podatke", height=150, key="text_nar")
        if st.button("Uvozi naročilnico"):
            st.session_state.narocilnica = parse_pasted_text(paste_nar, "narocilnica")
            st.success("Naročilnica uvožena!")
        
        if st.session_state.narocilnica and st.session_state.narocilnica.get('postavke'):
            df_nar = pd.DataFrame(st.session_state.narocilnica['postavke'])
            cols_to_show = [c for c in ['sifra', 'naziv', 'kolicina', 'em', 'cena'] if c in df_nar.columns]
            st.dataframe(df_nar[cols_to_show], use_container_width=True, hide_index=True, height=200)
            
    # --- 2. PREVZEMNICA ---
    with col2:
        st.markdown("**2. Prevzemnica**")
        paste_prev = st.text_area("Prilepite podatke", height=150, key="text_prev")
        if st.button("Uvozi prevzemnico"):
            st.session_state.prevzemnica = parse_pasted_text(paste_prev, "prevzemnica")
            st.success("Prevzemnica uvožena!")
        
        if st.session_state.prevzemnica and st.session_state.prevzemnica.get('postavke'):
            df_prev = pd.DataFrame(st.session_state.prevzemnica['postavke'])
            cols_to_show = [c for c in ['sifra', 'naziv', 'kolicina', 'em'] if c in df_prev.columns]
            st.dataframe(df_prev[cols_to_show], use_container_width=True, hide_index=True, height=200)

    # --- 3. RAČUN ---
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

        if st.session_state.racun and st.session_state.racun.get('postavke'):
            df_rac = pd.DataFrame(st.session_state.racun['postavke'])
            cols_to_show = [c for c in ['sifra', 'naziv', 'kolicina', 'em', 'cena'] if c in df_rac.columns]
            st.dataframe(df_rac[cols_to_show], use_container_width=True, hide_index=True, height=200)

with tab2:
    st.markdown("#### Uparjanje šifrantov")
    
    if st.button("🪄 Samodejno upari po nazivu"):
        if st.session_state.racun and st.session_state.narocilnica:
            nar_postavke = st.session_state.narocilnica.get('postavke', [])
            rac_postavke = st.session_state.racun.get('postavke', [])
            
            nov_mapping = dict(st.session_state.mapping)
            
            for r in rac_postavke:
                sifra_rac = str(r.get('sifra'))
                naziv_rac = str(r.get('naziv', '')).lower()
                
                if sifra_rac not in nov_mapping or nov_mapping[sifra_rac] == "":
                    for n in nar_postavke:
                        sifra_nar = str(n.get('sifra'))
                        naziv_nar = str(n.get('naziv', '')).lower()
                        
                        if naziv_rac in naziv_nar or naziv_nar in naziv_rac:
                            nov_mapping[sifra_rac] = sifra_nar
                            break
                            
            st.session_state.mapping = nov_mapping
            st.success("Samodejno uparjanje zaključeno!")
            st.rerun()
        else:
            st.warning("Za samodejno uparjanje morata biti naloženi naročilnica in račun.")

    if st.session_state.mapping:
        mapping_df = pd.DataFrame(list(st.session_state.mapping.items()), columns=["Šifra dobavitelja", "Šifra naročnika"])
    else:
        mapping_df = pd.DataFrame(columns=["Šifra dobavitelja", "Šifra naročnika"])

    edited_mapping = st.data_editor(
        mapping_df, 
        num_rows="dynamic", 
        use_container_width=True,
        key="mapping_editor"
    )
    
    if "Šifra dobavitelja" in edited_mapping.columns and "Šifra naročnika" in edited_mapping.columns:
        new_mapping = {}
        for _, row in edited_mapping.iterrows():
            sifra_dob = str(row["Šifra dobavitelja"]).strip()
            sifra_nar = str(row["Šifra naročnika"]).strip()
            
            if sifra_dob and sifra_dob.lower() != 'nan' and sifra_nar and sifra_nar.lower() != 'nan':
                new_mapping[sifra_dob] = sifra_nar
                
        if new_mapping != st.session_state.mapping:
            st.session_state.mapping = new_mapping

with tab3:
    st.markdown("#### Pravila pakiranja")
    if st.session_state.packaging:
        packaging_df = pd.DataFrame(list(st.session_state.packaging.items()), columns=["Šifra dobavitelja", "Faktor"])
    else:
        packaging_df = pd.DataFrame(columns=["Šifra dobavitelja", "Faktor"])
        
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
            # --- IZRAČUN ZNESKOV ZA KARTICE ---
            nar_skupaj = nar.get('znesek_brez_ddv', 0)
            if nar_skupaj == 0 and nar.get('postavke'):
                nar_skupaj = sum(float(p.get('kolicina', 0)) * float(p.get('cena', 0)) for p in nar.get('postavke', []))
                
            prev_skupaj = prev.get('znesek_brez_ddv', 0)
            if prev_skupaj == 0 and prev.get('postavke') and nar.get('postavke'):
                nar_cene = {str(p.get('sifra')): float(p.get('cena', 0)) for p in nar.get('postavke', [])}
                prev_skupaj = sum(float(p.get('kolicina', 0)) * nar_cene.get(str(p.get('sifra')), 0) for p in prev.get('postavke', []))
            
            rac_skupaj = rac.get('znesek_z_ddv', 0)
            if rac_skupaj == 0 and rac.get('postavke'):
                rac_skupaj = sum(float(p.get('kolicina', 0)) * float(p.get('cena', 0)) for p in rac.get('postavke', []))
            
            k1, k2, k3 = st.columns(3)
            with k1: st.markdown(f"<div class='card'><h4>Naročilnica</h4><b>{nar.get('st_dokumenta', '-')}</b><hr><div class='val'>{nar_skupaj:,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k2: st.markdown(f"<div class='card'><h4>Prevzemnica</h4><b>{prev.get('st_dokumenta', '-')}</b><hr><div class='val'>{prev_skupaj:,.2f} EUR</div></div>", unsafe_allow_html=True)
            with k3: st.markdown(f"<div class='card'><h4>Račun</h4><b>{rac.get('st_dokumenta', '-')}</b><hr><div class='val'>{rac_skupaj:,.2f} EUR</div></div>", unsafe_allow_html=True)
            
            st.markdown("---")
            st.markdown("#### Vizualna primerjava po vaši logiki (Cena: NAR, Količina: PRE)")
            st.info("💡 Namig: V tabeli lahko ročno popravite vrednosti, če opazite napake pri branju dokumentov.")
            
            nar_map = {str(p.get('sifra')): p for p in nar.get('postavke', [])}
            prev_map = {str(p.get('sifra')): p for p in prev.get('postavke', [])}
            rac_map = {str(p.get('sifra')): p for p in rac.get('postavke', [])}
            
            vse_sifre = sorted(set(list(nar_map.keys()) + list(prev_map.keys()) + list(rac_map.keys())))
            primerjava_rows = []
            
            for sifra in vse_sifre:
                n = nar_map.get(sifra, {})
                p = prev_map.get(sifra, {})
                r = rac_map.get(sifra, {})
                naziv = r.get('naziv') or n.get('naziv') or p.get('naziv') or '-'
                
                kolicina_prev_str = f"{p.get('kolicina', '-')} {p.get('em', '')}" if p else '-'
                kolicina_rac_str = f"{r.get('kolicina', '-')} {r.get('em', '')}" if r else '-'
                
                cena_nar = n.get('cena', '-')
                cena_rac = r.get('cena', '-')
                
                primerjava_rows.append({
                    "Kataloška": sifra,
                    "Naziv": naziv,
                    "Količina (PRE)": kolicina_prev_str,
                    "Cena (NAR)": cena_nar,
                    "Količina (RAČ)": kolicina_rac_str,
                    "Cena (RAČ)": cena_rac
                })
                
            if primerjava_rows:
                df_primerjava = pd.DataFrame(primerjava_rows)
                disabled_cols = ["Kataloška", "Naziv"]
                edited_df = st.data_editor(
                    df_primerjava,
                    use_container_width=True,
                    hide_index=True,
                    disabled=disabled_cols,
                    key="editor_primerjava" 
                )
            else:
                st.warning("Ni podatkov za primerjavo.")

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
                     kolicina_rac = f"{rp.get('kolicina')} (={rp.get('kolicina_osnovna'):.2f} {n.get('em','')})"
                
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
                st.pdf(st.session_state.pdf_bytes, height=800)
                st.download_button(
                    label="📥 Prenesi PDF za celozaslonski prikaz",
                    data=st.session_state.pdf_bytes,
                    file_name="racun.pdf",
                    mime="application/pdf",
                    use_container_width=True
                )
            else:
                st.info("PDF ni bil naložen.")
    else:
        st.info("Prosimo, uvozite vse tri dokumente v zavihku 'Nalaganje in urejanje'.")
