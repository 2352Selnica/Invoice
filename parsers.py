"""
Parsers - trenutno vrneta sample_data, kasneje se tu priklopi:
  - branje PDF (pdfplumber) 
  - klic REST/SOAP API na vaš IS
  - branje XML/CSV izvozov
"""

def load_narocilnica(source="sample"):
    from sample_data import NAROCILNICA
    return NAROCILNICA


def load_prevzemnica(source="sample"):
    from sample_data import PREVZEMNICA
    return PREVZEMNICA


def load_racun(source="sample"):
    from sample_data import RACUN
    return RACUN


# --- PRIMER integracije z IS (pripravljeno za kasneje) ---
# def load_narocilnica_from_api(base_url, order_id, token):
#     import requests
#     r = requests.get(f"{base_url}/orders/{order_id}", headers={"Authorization": f"Bearer {token}"})
#     r.raise_for_status()
#     data = r.json()
#     return {
#         "st_dokumenta": data["number"],
#         "postavke": [
#             {"poz": i+1, "sifra": it["sku"], "naziv": it["name"],
#              "kolicina": it["qty"], "em": it["uom"], "cena": it["price"], "ddv": it["vat"]}
#             for i, it in enumerate(data["items"])
#         ],
#         ...
#     }
