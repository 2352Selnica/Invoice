import re
from difflib import SequenceMatcher

def _norm(s: str) -> str:
    if s is None: return ""
    return re.sub(r"\s+", " ", str(s)).strip().lower()

def _similar(a: str, b: str) -> float:
    return SequenceMatcher(None, _norm(a), _norm(b)).ratio()

def _find_match(item, pool, sifra_key="sifra", naziv_key="naziv", threshold=0.55):
    for p in pool:
        if p.get(sifra_key) and item.get(sifra_key) and _norm(p[sifra_key]) == _norm(item[sifra_key]):
            return p, 1.0
    best, score = None, 0.0
    for p in pool:
        s = _similar(item.get(naziv_key, ""), p.get(naziv_key, ""))
        if s > score:
            best, score = p, s
    if score >= threshold:
        return best, score
    return None, score

def three_way_match(narocilnica: dict, prevzemnica: dict, racun: dict) -> dict:
    results = []
    narocilo_pool = list(narocilnica["postavke"])

    for r_post in racun["postavke"]:
        matched, score = _find_match(r_post, narocilo_pool)
        if matched is None:
            results.append({"racun": r_post, "narocilo": None, "prevzem": None, "status": "napaka", "opomba": "Postavke ni v naročilu"})
            continue

        prevzem, _ = _find_match(r_post, prevzemnica["postavke"])
        k_nar = matched["kolicina"]
        k_prev = prevzem["kolicina"] if prevzem else 0
        k_rac = r_post["kolicina"]

        if k_prev > k_rac:
            status = "manjka_na_racunu"
        elif k_nar == k_prev == k_rac:
            status = "ujemanje"
        elif _norm(matched.get("sifra")) != _norm(r_post.get("sifra")):
            status = "poimenovanje"
        else:
            status = "odstopanje_kolicine"

        results.append({"racun": r_post, "narocilo": matched, "prevzem": prevzem, "status": status, "opomba": "", "match_score": round(score, 2)})

    diff = racun["znesek_z_ddv"] - narocilnica["znesek_z_ddv"]
    return {"postavke": results, "skupna_razlika_eur": round(diff, 2)}
