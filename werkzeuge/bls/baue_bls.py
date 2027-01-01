"""Baut app/src/main/assets/bls.tsv.gzip aus dem Bundeslebensmittelschlüssel (BLS 4.0, Max Rubner-Institut, CC BY 4.0).

Aufruf: python3 -I baue_bls.py BLS_4_0_Daten_2025_DE.xlsx BLS_4_0_Components_DE_EN.xlsx ziel.tsv.gzip
Braucht openpyxl (pip install openpyxl).

Spalten der Zieldatei (Tab-getrennt, eine Zeile je Lebensmittel):
code, name, suchwoerter, einheit, kcal, fett, gesfett, kh, zucker, ballaststoffe, eiweiss, salz,
beliebtheit, portionen ("Label=Gramm=1" für Standard, mit "|" getrennt), mikros (wie core.Mikros.kodiere),
ersetzt (IDs der alten Startdaten, die dieses Lebensmittel ersetzt, mit "," getrennt)
"""
import gzip, re, sys, unicodedata
import openpyxl

daten, komponenten, ziel = sys.argv[1:4]

# ---------- Einheiten der Nährstoffe (kJ, kcal, g, mg, µg) ----------
einheit_von = {}
for r in openpyxl.load_workbook(komponenten, read_only=True).worksheets[0].iter_rows(min_row=2, values_only=True):
    if r[1]:
        einheit_von[r[1]] = r[4]
FAKTOR = {'g': 1.0, 'mg': 1e-3, 'µg': 1e-6}

# BLS-Code -> Schlüssel wie bei Open Food Facts (core.Mikros), Werte dort immer in Gramm
MIKROS = {
    'CHORL': 'cholesterol', 'ALC': 'alcohol', 'VITA': 'vitamin-a', 'THIA': 'vitamin-b1', 'RIBF': 'vitamin-b2',
    'NIA': 'vitamin-pp', 'PANTAC': 'pantothenic-acid', 'VITB6': 'vitamin-b6', 'BIOT': 'biotin', 'FOL': 'vitamin-b9',
    'VITB12': 'vitamin-b12', 'VITC': 'vitamin-c', 'VITD': 'vitamin-d', 'VITE': 'vitamin-e', 'VITK': 'vitamin-k',
    'CA': 'calcium', 'CLD': 'chloride', 'CR': 'chromium', 'FE': 'iron', 'FD': 'fluoride', 'ID': 'iodine',
    'K': 'potassium', 'CU': 'copper', 'MG': 'magnesium', 'MN': 'manganese', 'MO': 'molybdenum', 'P': 'phosphorus',
    'ZN': 'zinc',
}

# ---------- Grundnahrungsmittel der alten Startdaten: BLS-Code, Portionen, Beliebtheit ----------
# Die App ersetzt damit ihre 67 gerundeten Startwerte (Tagebuch, Favoriten und Rezepte werden umgehängt).
START = {
    'start:apfel': 'F110100', 'start:banane': 'F503100', 'start:birne': 'F130100', 'start:orange': 'F603100',
    'start:erdbeeren': 'F301100', 'start:weintrauben': 'F310100', 'start:heidelbeeren': 'F304100',
    'start:kiwi': 'F514100', 'start:tomate': 'G561100', 'start:gurke': 'G520100', 'start:paprika-rot': 'G543100',
    'start:karotte': 'G620100', 'start:brokkoli-gekocht': 'G312132', 'start:kopfsalat': 'G105100',
    'start:kartoffeln-gekocht': 'K110132', 'start:pommes-frites': 'X654042', 'start:reis-gekocht': 'C352032',
    'start:nudeln-gekocht': 'E401032', 'start:nudeln-roh': 'E401000', 'start:haferflocken': 'C133000',
    'start:muesli-mit-fruechten': 'C512600', 'start:vollkornbrot': 'B101000', 'start:mischbrot': 'B271000',
    'start:broetchen-weizen': 'B511000', 'start:toastbrot': 'B314000', 'start:knaeckebrot': 'B6A2100',
    'start:butter': 'Q611000', 'start:margarine': 'Q400000', 'start:olivenoel': 'Q120000', 'start:honig': 'S120000',
    'start:konfituere-erdbeere': 'S132000', 'start:nuss-nougat-creme': 'S145000', 'start:milch-1-5': 'M111200',
    'start:milch-3-5': 'M111300', 'start:joghurt-natur-3-5': 'M141300', 'start:magerquark': 'M713100',
    'start:skyr-natur': 'M710100', 'start:huettenkaese': 'M711100', 'start:gouda-45-f-i-tr': 'M402600',
    'start:mozzarella': 'M032100', 'start:ei-gekocht': 'E111132', 'start:ruehrei': 'Y720163',
    'start:haehnchenbrust-gebraten': 'V416182', 'start:rinderhack-gebraten': 'U010182',
    'start:schweineschnitzel-paniert': 'U952000', 'start:bratwurst': 'W222172', 'start:kochschinken': 'W424000',
    'start:salami': 'W140000', 'start:thunfisch-im-eigenen-saft': 'T121902', 'start:tofu-natur': 'H861000',
    'start:walnuesse': 'H120100', 'start:mandeln': 'H210100', 'start:erdnussbutter': 'H880200',
    'start:vollmilchschokolade': 'S539900', 'start:gummibaerchen': 'S361000', 'start:kartoffelchips': 'K280100',
    'start:pizza-margherita': 'X912033', 'start:doener-kebab': 'Y921062', 'start:kaffee-schwarz': 'N410100',
    'start:cappuccino': 'N414000', 'start:orangensaft': 'F603600', 'start:cola': 'N330000',
    'start:bier-pils': 'P163000', 'start:rotwein-trocken': 'P2A3000',
}
if len(sys.argv) > 4:  # optional: startdaten.json für Portionen und Beliebtheit
    import json
    start = {l['id']: l for l in json.load(open(sys.argv[4], encoding='utf-8'))['lebensmittel']}
else:
    start = {}
START_NACH_CODE = {}
for sid, code in START.items():
    START_NACH_CODE.setdefault(code, []).append(sid)


def normalisiere(s):
    """Wie core.SuchText.normalisiere."""
    s = s.lower().replace('ä', 'ae').replace('ö', 'oe').replace('ü', 'ue').replace('ß', 'ss')
    s = ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')
    return re.sub(r'\s+', ' ', re.sub(r'[^a-z0-9 ]', ' ', s)).strip()


# Alltagswörter, die im amtlichen Namen fehlen ("Teigwaren" -> "nudeln")
SYNONYME = {
    'teigwaren': 'nudeln pasta', 'eierteigwaren': 'nudeln pasta', 'vollkornteigwaren': 'nudeln pasta vollkornnudeln',
    'broccoli': 'brokkoli', 'huehnerei': 'ei eier', 'weizentoastbrot': 'toast',
    'buttertoastbrot': 'toast', 'speisequark': 'quark', 'magerstufe': 'magerquark', 'koerniger': 'huettenkaese cottage',
    'colagetraenk': 'cola', 'pilsner': 'pils', 'gemuesepaprika': 'paprika', 'fruchtgummi': 'gummibaerchen',
    'weizenbroetchen': 'semmel', 'haehnchen': 'huhn huehnchen haehnchenbrust', 'hackfleisch': 'hack rinderhack',
    'moehre': 'karotte', 'karotte': 'moehre', 'schwein': 'schweine', 'rind': 'rinder', 'kalb': 'kalbs',
    'kartoffel': 'kartoffeln', 'erdnussbutter': 'erdnusscreme', 'trinkwasser': 'wasser', 'sojadrink': 'sojamilch',
    'haferdrink': 'hafermilch', 'konfituere': 'marmelade',
}
# Wortende, das als eigenes Suchwort dazukommt ("roggenmischbrot" findet man mit "brot" und "mischbrot")
ENDUNGEN = ['mischbrot', 'vollkornbrot', 'toastbrot', 'knaeckebrot', 'broetchen', 'brot', 'milch', 'joghurt',
            'quark', 'kaese', 'wurst', 'schinken', 'saft', 'nektar', 'schorle', 'bier', 'wein', 'reis', 'nudeln',
            'kuchen', 'torte', 'salat', 'suppe', 'sauce', 'sosse', 'fleisch', 'filet', 'oel', 'butter', 'eis',
            'schokolade', 'tee', 'kaffee', 'margarine', 'mehl', 'zucker', 'schnitzel', 'steak', 'braten', 'kekse',
            'chips', 'creme', 'pudding', 'brei', 'auflauf', 'eintopf', 'gemuese', 'sahne', 'honig', 'senf']


GETREIDE = re.compile(r'^(Hafer|Gerste|Mais|Reis|Weizen|Roggen|Dinkel|Buchweizen|Hartweizen|Weichweizen|Hirse|Grünkern|Amaranth|Quinoa) '
                      r'(Flocken|Mehl|Kleie|Grieß|Stärke|Schrot)\b')


def alltagsname(name):
    """'Hafer Flocken' -> 'Haferflocken', 'Gerste Mehl' -> 'Gerstenmehl' (so sucht und schreibt man es)."""
    return GETREIDE.sub(lambda m: ('Gersten' if m.group(1) == 'Gerste' else m.group(1)) + m.group(2).lower(), name)


def suchwoerter(norm):
    woerter = norm.split()
    dazu = []
    for w in woerter:
        if w in SYNONYME:
            dazu += SYNONYME[w].split()
        for e in ENDUNGEN:
            if w.endswith(e) and len(w) >= len(e) + 3 and not w.endswith(('schwein', 'preis')):
                dazu.append(e)
                break
    return ' '.join(dict.fromkeys(w for w in dazu if w not in woerter))


def einheit(code, name):
    """Getränke zählen in ml (die BLS-Werte gelten je 100 g, bei Getränken ist das fast dasselbe)."""
    n = name.lower()
    if re.search(r'pulver|granulat|extrakt|konzentrat|getrocknet|trockenprodukt|kapsel', n):
        return 'g'
    if code[0] in 'NP':
        return 'ml'
    if code[0] == 'F' and re.search(r'saft|nektar|schorle|smoothie', n):
        return 'ml'
    if code[0] == 'M' and re.search(r'^(vollmilch|milch|buttermilch|kefir|molke|kakao|milchmischgetränk|trinkjoghurt)', n) \
            and re.search(r'frisch|pasteurisiert|ultrahoch|erhitzt|laktosefrei|getränk|trink|kefir|buttermilch|molke', n):
        return 'ml'
    if re.search(r'drink\b|drink,|drink ', n) and code[0] in 'HM':
        return 'ml'
    return 'g'


def zahl(v):
    if v is None or v == '':
        return None
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def t(v):
    return '' if v is None else ('%.4g' % v)


wb = openpyxl.load_workbook(daten, read_only=True)
zeilen = wb.worksheets[0].iter_rows(values_only=True)
kopf = next(zeilen)
spalte = {h.split(' ')[0]: i for i, h in enumerate(kopf) if h and '[' in h}
anzahl = 0
with gzip.open(ziel, 'wt', encoding='utf-8', compresslevel=9) as out:
    out.write('code\tname\tsuchwoerter\teinheit\tkcal\tfett\tgesfett\tkh\tzucker\tballaststoffe\teiweiss\tsalz'
              '\tbeliebtheit\tportionen\tmikros\tersetzt\n')
    for r in zeilen:
        code, name = r[0], alltagsname((r[1] or '').strip())
        if not code or not name:
            continue
        w = lambda k: zahl(r[spalte[k]])
        kcal = w('ENERCC')
        if kcal is None:
            continue
        norm = normalisiere(name)
        e = einheit(code, name)
        woerter = norm.split()
        beliebt = max(0, 120 - 10 * len(woerter)) + (40 if 'roh' in woerter else 0)
        portionen = []
        for sid in START_NACH_CODE.get(code, []):
            s = start.get(sid)
            if s:
                beliebt = max(beliebt, 1000 + s.get('beliebtheit', 0))
                portionen += [p for p in s.get('portionen', []) if not re.fullmatch(r'100 (g|ml)', p['label'])]
        gesehen = set()
        ptext = '|'.join(f"{p['label']}={p['gramm']:g}={1 if p.get('standard') else 0}"
                         for p in portionen if not (p['label'] in gesehen or gesehen.add(p['label'])))
        mikros = []
        for bls, off in MIKROS.items():
            v = w(bls) if bls in spalte else None
            if v is not None and v > 0:
                mikros.append(f"{off}={v * FAKTOR[einheit_von[bls]]:.6g}")
        out.write('\t'.join([code, name.replace('\t', ' '), suchwoerter(norm), e, t(kcal), t(w('FAT')), t(w('FASAT')),
                             t(w('CHO')), t(w('SUGAR')), t(w('FIBT')), t(w('PROT625')), t(w('NACL')), str(beliebt),
                             ptext, ';'.join(mikros), ','.join(START_NACH_CODE.get(code, []))]) + '\n')
        anzahl += 1
print('Lebensmittel', anzahl)
