def parse_xml_invoice(file_path):
    """Izvleče podatke iz eSlog 2.0 XML računa."""
    try:
        # Poskusimo prebrati kot UTF-8
        tree = ET.parse(file_path)
    except ET.ParseError:
        # Če ne gre, poskusimo prebrati surovo in popraviti morebitne napake
        with open(file_path, 'rb') as f:
            xml_data = f.read()
        # Preberemo z zamenjavo neveljavnih znakov
        xml_str = xml_data.decode('utf-8', errors='replace')
        root = ET.fromstring(xml_str.encode('utf-8'))
        tree = ET.ElementTree(root)

    root = tree.getroot()
    ns = {'ns': 'urn:eslog:2.00'}
    
    invoice_no = root.find('.//ns:D_1004', ns).text
    supplier = root.find('.//ns:S_NAD/ns:C_C080/ns:D_3036', ns).text
    
    items = []
    for sg26 in root.findall('.//ns:G_SG26', ns):
        sifra = sg26.find('.//ns:S_PIA/ns:C_C212/ns:D_7140', ns).text
        naziv = sg26.find('.//ns:S_IMD/ns:C_C273/ns:D_7008', ns).text
        kolicina = float(sg26.find('.//ns:S_QTY/ns:C_C186/ns:D_6060', ns).text)
        
        cena_node = sg26.find('.//ns:G_SG29/ns:S_PRI/ns:C_C509[ns:D_5125="AAB"]/ns:D_5118', ns)
        cena = float(cena_node.text) if cena_node is not None else 0.0
        
        popust_node = sg26.find('.//ns:G_SG39/ns:G_SG41/ns:S_PCD/ns:C_C501/ns:D_5482', ns)
        popust = float(popust_node.text) if popust_node is not None else 0.0
        
        ddv = float(sg26.find('.//ns:G_SG34/ns:S_TAX/ns:C_C243/ns:D_5278', ns).text)
        
        items.append({
            "Šifra": sifra,
            "Naziv": naziv,
            "Količina_R": kolicina,
            "Cena_R": cena,
            "Popust_R": popust,
            "DDV_R": ddv,
            "Vrednost_R": round(kolicina * cena, 2)
        })
    return {"Račun": invoice_no, "Dobavitelj": supplier, "Postavke": items}

def parse_txt_narocilnica(file_path):
    """Izvleče podatke iz ERP TXT izvoza naročilnice (podpira Windows-1250)."""
    items = []
    # POPRAVEK: Dodan errors='replace' in poskus z Windows-1250, če UTF-8 odpove
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    except UnicodeDecodeError:
        with open(file_path, 'r', encoding='windows-1250', errors='replace') as f:
            lines = f.readlines()

    for line in lines:
        if line.startswith('*START') or not line.strip():
            continue
        
        # Prilagojen regex, ki bolje ujame vaš format iz slike
        # Primer iz vaše datoteke: "001 110683 Docetaksel Accord 160mg/8ml konc.razt.in 000005 KOS 000000042409"
        # Opazil sem, da so vmes presledki, zato regex malo prilagodimo.
        match = re.match(r'(\d{3})\s+(\d{6})\s+(.+?)\s+(\d{6})\s+KOS\s+(\d{12})', line)
        if match:
            poz, sifra, naziv, kolicina_str, cena_str = match.groups()
            items.append({
                "Šifra": sifra,
                "Naziv": naziv.strip(),
                "Količina_N": int(kolicina_str),
                "Cena_N": int(cena_str) / 10000.0 
            })
    return items
