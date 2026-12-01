import streamlit as st
import pandas as pd

from parsers import load_narocilnica, load_prevzemnica, load_racun
from matcher import three_way_match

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
div[data-testid="stDataFrame"] { font-size: 13px; }
</style>
""", unsafe_allow_html=True)

# ---------------- HEADER ----------------
st.markdown("### Finančni portal · 3-smerno ujemanje (Three-Way Match)")

nar = load_narocilnica()
prev = load_prevzemnica()
rac = load_racun()

# info čipi
chip_cols = st.columns([1.2, 1.2, 1.2, 1.2, 1.2, 1.6])
chips = [
    ("Naročilo", nar["st_dokumenta"]),
    ("Prevzemnica", prev["st_dokumenta"]),
    ("Račun", rac["st_dokumenta"]),
    ("Dobavitelj", nar["dobavitelj"]),
    ("Kupec", nar["kupec"]),
]
for c, (label, val) in zip(chip_cols, chips):
    c.markdown(
        f"<div style='background:#f1f3f6;border-radius:18px;padding:6px 12px;"
        f"font-size:12px;'><b>{label}:</b> {val}</div>",
        unsafe_allow_html=True
    )
with chip_cols[-1]:
    st.text_input("Iskanje po artiklih...", label_visibility="collapsed", placeholder="🔍 Iskanje po artiklih...")

st.markdown("---")

# ---------------- 3 KARTICE + PDF PREVIEW ----------------
left, right = st.columns([1.35, 1])

with left:
    st.markdown("#### Three-Way Match Workspace")
    k1, k2, k3 = st.columns(3)
    with k1:
        st.markdown(f"""
        <div class='card'>
          <h4>Naročilnica <span class='badge badge-po'>PO</span></h4>
          <div style='font-weight:700'>{nar['st_dokumenta']}</div>
          <div style='font-size:12px;color:#777'>Datum: {nar['datum']}</div>
          <hr style='margin:8px 0'>
          <div style='font-size:12px;color:#777'>Naročilo</div>
          <div class='val'>{nar['znesek_brez_ddv']:,.2f} EUR</div>
        </div>""", unsafe_allow_html=True)
    with k2:
        st.markdown(f"""
        <div class='card'>
          <h4>Prevzemnica <span class='badge badge-gr'>GR</span></h4>
          <div style='font-weight:700'>{prev['st_dokumenta']}</div>
          <div style='font-size:12px;color:#777'>Datum: {prev['datum']}</div>
          <hr style='margin:8px 0'>
          <div style='font-size:12px;color:#777'>Prejeto</div>
          <div class='val'>{(nar['znesek_brez_ddv']*0.985):,.2f} EUR</div>
        </div>""", unsafe_allow_html=True)
    with k3:
        st.markdown(f"""
        <div class='card'>
          <h4>Račun dobavitelja <span class='badge badge-inv'>INV</span></h4>
          <div style='font-weight:700'>{rac['st_dokumenta']}</div>
          <div style='font-size:12px;color:#777'>Datum: {rac['datum']}</div>
          <hr style='margin:8px 0'>
          <div style='font-size:12px;color:#777'>Za plačilo</div>
          <div class='val'>{rac['znesek_z_ddv']:,.2f} EUR</div>
        </div>""", unsafe_allow_html=True)

    # ---------------- REZULTAT ----------------
    result = three_way_match(nar, prev, rac)

    rows = []
    for r in result["postavke"]:
        n = r["narocilo"] or {}
        p = r["prevzem"] or {}
        rp = r["racun"]
        rows.append({
            "POZ": rp["poz"],
            "OPIS ARTIKLA (NAROČILO / RAČUN)": f"{n.get('naziv','?')} / {rp['naziv']}",
            "ŠIFRA PREVZ.": n.get("sifra", "-"),
            "NAROČENO (KOL./EM)": f"{n.get('kolicina','-')} {n.get('em','')}",
            "PREVZETO (KOL./EM)": f"{p.get('kolicina','-')} {p.get('em','')}",
            "RAČUN (KOL./EM)": f"{rp['kolicina']} {rp['em']}",
            "STATUS": r["status"],
        })

    df = pd.DataFrame(rows)

    def color_status(s):
        if s == "ujemanje":
            return "background-color:#e6f6e6;color:#2e7d32;font-weight:600;"
        if s == "manjka_na_racunu":
            return "background-color:#fde8e8;color:#b42318;font-weight:600;"
        if s == "odstopanje_kolicine":
            return "background-color:#fde8e8;color:#b42318;font-weight:600;"
        if s == "poimenovanje":
            return "background-color:#fff4d6;color:#a57500;font-weight:600;"
        return "background-color:#f1f3f6;"

    label_map = {
        "ujemanje": "✓ Ujemanje",
        "manjka_na_racunu": "✗ Manjka na računu",
        "odstopanje_kolicine": "✗ Odstopanje v količini",
        "poimenovanje": "⚠ Poimenovanje / Pakiranje",
        "napaka": "✗ Napaka",
    }
    df["STATUS"] = df["STATUS"].map(label_map)

    styled = df.style.applymap(
        lambda v: color_status(
            {v2: k for k, v2 in label_map.items()}.get(v, "")
        ),
        subset=["STATUS"],
    )
    st.dataframe(styled, use_container_width=True, hide_index=True)

    # opozorilo
    st.markdown(f"""
    <div style='background:#fff4d6;border-left:4px solid #d69e00;padding:10px 14px;border-radius:6px;margin-top:10px;font-size:13px;'>
    ⚠️ <b>Razhajanja:</b> Manjka na računu, Odstopanje v količini, Poimenovanje/Pakiranje.<br>
    <b>Skupna razlika:</b> {result['skupna_razlika_eur']:+,.2f} EUR.
    </div>""", unsafe_allow_html=True)

    # gumbi
    b1, b2, b3 = st.columns([1, 1, 1])
    b1.button("📤 Izvozi poročilo", use_container_width=True)
    b2.button("✗ Zavrni / V reševanje", use_container_width=True)
    b3.button("✓ Potrdi račun za plačilo", type="primary", use_container_width=True)

with right:
    # placeholder za PDF preview - kasneje se naloži pravi PDF iz IS
    st.markdown("#### Predogled računa")
    st.info(f"Tu bo prikazan PDF računa {rac['st_dokumenta']}. "
            "V fazi integracije z IS se PDF naloži preko API-ja.")
    st.markdown(f"""
    <div style='background:#0f1115;border-radius:10px;padding:20px;color:#ddd;height:600px;overflow:auto;font-family:monospace;font-size:12px;'>
    <div style='background:white;color:#111;padding:20px;border-radius:4px;'>
      <h3 style='color:#a41b5c;margin:0'>Sanolabor</h3>
      <div style='text-align:right'>RAČUN: {rac['st_dokumenta']}</div>
      <hr>
      <table style='width:100%;font-size:11px;'>
        <tr><th>POZ</th><th>OPIS</th><th>KOLIČINA</th><th>CENA</th></tr>
        {''.join(f"<tr><td>{p['poz']}</td><td>{p['naziv'][:30]}</td><td>{p['kolicina']} {p['em']}</td><td>{p['cena']:.2f}</td></tr>" for p in rac['postavke'])}
      </table>
      <hr>
      <div style='text-align:right'><b>Za plačilo: {rac['znesek_z_ddv']:,.2f} EUR</b></div>
    </div>
    </div>""", unsafe_allow_html=True)
