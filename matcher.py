import re
from difflib import SequenceMatcher

def _norm(s: str) -> str:
    if s is None: return ""
    return re.sub(r"\s+", " ", str(s)).strip().lower()

def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()

def _find_match(item, pool, mapping_table=None, sifra_key="sifra", naziv_key="naziv", threshold=0.55):
    if mapping_table is None: mapping_table = {}
    item_sifra = str(item.get(sifra_key, ""))
    mapped_sifra = mapping_table.get(item_sifra, item_sifra)
    
    for p in pool:
        if p.get(sifra_key) and _norm(p[sifra_key]) == _norm(mapped_sifra): return p, 1.0
    for p in pool:
        if p.get(sifra_key) and _norm(p[sifra_key]) == _norm(item_sifra): return p, 1.0

    best, score = None, 0.0
    for p in pool:
        s = _similar(item.get(naziv_key, ""), p.get(naziv_key, ""))
        if s > score: best, score = p, s
    if score >= threshold: return best, score
    return None, score

def three_way_match(narocilnica: dict, prevzemnica: dict, racun: dict, mapping_table: dict, packaging_rules: dict) -> dict:
    results = []
    narocilo_pool = list(narocilnica.get("postavke", []))

    for r_post in racun.get("postavke", []):
        matched, score = _find_match(r_post, narocilo_pool, mapping_table)
        if matched is None:
            results.append({"racun": r_post, "narocilo": None, "prevzem": None, "status": "napaka", "opomba": "Postavke ni v naročilu"})
            continue

        prevzem, _ = _find_match(r_post, prevzemnica.get("postavke", []), mapping_table)
        sifra_rac = str(r_post.get("sifra", ""))
        faktor = float(packaging_rules.get(sifra_rac, 1.0))
        
        k_rac_osnovna = r_post.get("kolicina", 0) * faktor
        k_nar = matched.get("kolicina", 0)
        k_prev = prevzem.get("kolicina", 0) if prevzem else 0

        if k_prev > k_rac_osnovna: status = "manjka_na_racunu"
        elif k_nar == k_prev == k_rac_osnovna: status = "ujemanje"
        else: status = "odstopanje_kolicine"

        r_post["kolicina_osnovna"] = k_rac_osnovna
        results.append({"racun": r_post, "narocilo": matched, "prevzem": prevzem, "status": status, "opomba": ""})

    diff = (racun.get("znesek_z_ddv", 0) or 0) - (narocilnica.get("znesek_z_ddv", 0) or 0)
    return {"postavke": results, "skupna_razlika_eur": round(diff, 2)}
