import json, re, collections, sys

SRC = sys.argv[1] if len(sys.argv) > 1 else 'parsed.json'
DST = sys.argv[2] if len(sys.argv) > 2 else 'data.json'

d = json.load(open(SRC))
FY = sorted(int(k) for k in d)


def clean(n):
    n = n.replace('…', ' ').replace('…', ' ')
    n = re.sub(r'\.{2,}', ' ', n)
    n = re.sub(r'\s+', ' ', n).strip().rstrip('. ').strip()
    n = re.sub(r'(,.*?)\s+0$', r'\1', n)  # stray "0" typo after a few practitioner names
    return n


def key(n):
    k = n.lower().replace('.', ' ').replace("’", "'")
    k = re.sub(r'\s*,\s*', ', ', k)
    k = re.sub(r'\s+', ' ', k).strip()
    return k


def org_type(n, sec):
    if sec != 'Organizations':
        return sec
    l = n.lower()
    if 'division of family practice' in l or 'div of family practice' in l or 'division' in l and 'family' in l:
        return 'Division of Family Practice'
    if re.search(r'x-ray|imaging|radiolog|roentgen|ultrasound|mri|nuclear', l): return 'Imaging'
    if re.search(r'lab(oratory|oratories|s)?\b|laborator|lifelabs|diagnostic services|patholog', l): return 'Laboratory'
    if re.search(r'hospital|hosp\b|health cent|health centre|health center|hlth ctr|care centre|surgery cent|diagnosis & treatment|diagnostic centre', l): return 'Hospital / Health Centre'
    if re.search(r'midwi|birth', l): return 'Midwifery'
    if re.search(r'association|society|committee|council|employers|coordination', l): return 'Association / Society'
    if re.search(r'primary care|upcc|family medicine|inpatient|in-patient|pediatricians|ob/?gyn|surgeons|maternity|clinic|medical|family practice|physicians|group|associates|inc\b|corporation|ltd|health', l): return 'Clinic / Group'
    return 'Other organization'


# latest-year specialty lookup
latest = {}
dup2026 = collections.Counter()
for r in d['2026']['rows']:
    if r['section'] == 'Practitioners':
        k = key(clean(r['name']))
        dup2026[k] += 1
        latest[k] = (r['profession'] or 'Unknown', r['specialty'] or 'Unknown')

names, nidx = [], {}
display = {}
for fy in FY:
    for r in d[str(fy)]['rows']:
        display[key(clean(r['name']))] = clean(r['name'])  # latest spelling wins

cats = {'sec': [], 'prof': [], 'spec': [], 'otype': []}
cidx = {k: {} for k in cats}


def ci(kind, v):
    m = cidx[kind]
    if v not in m:
        m[v] = len(cats[kind]); cats[kind].append(v)
    return m[v]


cols = {k: [] for k in ['y', 'n', 's', 'p', 'sp', 'src', 'ot', 'a', 'pg']}
for yi, fy in enumerate(FY):
    for r in d[str(fy)]['rows']:
        nm = clean(r['name']); k = key(nm)
        if k not in nidx:
            nidx[k] = len(names); names.append(display[k])
        sec = r['section']
        if sec == 'Practitioners':
            if r['specialty']:
                prof, spec, src = r['profession'] or 'Unknown', r['specialty'], 1
            elif k in latest and dup2026[k] == 1:
                prof, spec, src = latest[k][0], latest[k][1], 2
            else:
                prof, spec, src = 'Unknown', 'Unknown', 0
        else:
            prof, spec, src = '—', '—', 0
        cols['y'].append(yi); cols['n'].append(nidx[k])
        cols['s'].append(ci('sec', sec)); cols['p'].append(ci('prof', prof)); cols['sp'].append(ci('spec', spec))
        cols['src'].append(src); cols['ot'].append(ci('otype', org_type(nm, sec)))
        cols['a'].append(round(r['amount'] * 100)); cols['pg'].append(r['page'])

years = []
for fy in FY:
    rows = d[str(fy)]['rows']
    years.append({'fy': fy, 'label': f'{fy-1}/{str(fy)[2:]}', 'published': d[str(fy)]['total'],
                  'parsed': round(sum(r['amount'] for r in rows), 2), 'n': len(rows), 'file': re.sub(r'^[0-9a-f]{8}-', '', d[str(fy)]['file'])})

out = {'years': years, 'names': names, 'cats': cats, 'cols': cols}
json.dump(out, open(DST, 'w'), separators=(',', ':'))
print(len(names), sum(len(v) for v in cols.values()) // len(cols))
c = collections.Counter((years[y]['fy'], cats['sec'][s], src) for y, s, src in zip(cols['y'], cols['s'], cols['src']) if cats['sec'][s] == 'Practitioners')
for fy in FY: print(fy, c[(fy, 'Practitioners', 1)], c[(fy, 'Practitioners', 2)], c[(fy, 'Practitioners', 0)])
print(collections.Counter(cats['otype'][o] for o, s in zip(cols['ot'], cols['s']) if cats['sec'][s] == 'Organizations'))
