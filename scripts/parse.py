import pdfplumber, re, sys, json, glob, os

AMT = re.compile(r'^\(?-?\$?[\d,]+\.\d\d\)?$')
SECTIONS = [
    ('payments to practitioners', 'Practitioners'),
    ('payments to organizations', 'Organizations'),
    ('payments to health', 'Health Authorities'),
    ('payments to bcma', 'Doctors of BC (BCMA)'),
    ('payments to doctors', 'Doctors of BC (BCMA)'),
    ('payments to the bcma', 'Doctors of BC (BCMA)'),
    ('doctors of bc', 'Doctors of BC (BCMA)'),
    ('other accounts', 'Other Accounts'),
    ('total expenditures', 'TOTAL'),
]
PROFESSIONS = {'PHYSICIANS': 'Physician', 'DENTISTS': 'Dentist',
               'SUPPLEMENTARY BENEFITS PRACTITIONERS': 'Supplementary Benefits',
               'MIDWIVES': 'Midwife', 'OPTOMETRISTS': 'Optometrist', 'OSTEOPATHY': 'Physician'}
SKIP = re.compile(r'(MEDICAL SERVICES COMMISSION\s*[–-]|^(\d+\s+)?BRITISH COLUMBIA(\s+\d+)?$|^\$$|^\d+$|^AUTHORITIES$)')
GLUED = re.compile(r'^(.*[^\d,\s-])(-?\d{1,3}(?:,\d{3})*\.\d\d)$')
DOTS = re.compile(r'^\.+$')


def split_glued(words):
    words = sorted(words, key=lambda w: (round(w['top']), w['x0']))
    merged = []
    for w in words:
        p = merged[-1] if merged else None
        if p and abs(p['top'] - w['top']) < 1 and w['x0'] - p['x1'] < 1 and re.fullmatch(r'[\d,.]+', w['text']) \
                and (AMT.match(p['text'] + w['text']) or GLUED.match(p['text'] + w['text'])):
            merged[-1] = dict(p, text=p['text'] + w['text'], x1=w['x1'])
        else:
            merged.append(w)
    out = []
    for w in merged:
        m = GLUED.match(w['text'])
        if m and not AMT.match(w['text']):
            pre, am = m.group(1), m.group(2)
            frac = len(pre) / len(w['text'])
            xm = w['x0'] + (w['x1'] - w['x0']) * frac
            out.append(dict(w, text=pre, x1=xm))
            out.append(dict(w, text=am, x0=xm + 0.1))
        else:
            out.append(w)
    return out


def parse_amount(s):
    neg = s.startswith('-') or s.startswith('(')
    v = float(re.sub(r'[^\d.]', '', s))
    return -v if neg else v


def clean_name(s):
    s = re.sub(r'\.{2,}', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    s = s.rstrip('. ').strip()
    return s


def lines_of(words, tol=3):
    words = sorted(words, key=lambda w: (round(w['top']), w['x0']))
    lines = []
    for w in words:
        if lines and abs(lines[-1]['top'] - w['top']) <= tol:
            lines[-1]['words'].append(w)
        else:
            lines.append({'top': w['top'], 'words': [w]})
    for l in lines:
        l['words'].sort(key=lambda w: w['x0'])
        l['text'] = ' '.join(w['text'] for w in l['words'])
    return lines


def parse(path):
    import pickle
    cp = os.path.join(CACHE, os.path.basename(path) + '.pkl')
    if os.path.exists(cp):
        pages = pickle.load(open(cp, 'rb'))
    else:
        pdf = pdfplumber.open(path)
        pages = [(pg.width, pg.extract_words(x_tolerance=1.5, y_tolerance=2), pg.extract_text() if i < 8 else '') for i, pg in enumerate(pdf.pages)]
        pickle.dump(pages, open(cp, 'wb'))
    fy = None
    rows, total = [], None
    section = None
    profession, specialty = None, None
    started = False
    pending = ''
    issues = []
    for pi, (W, raw, ptxt) in enumerate(pages):
        words = split_glued(raw)
        if fy is None:
            t = ptxt or ''
            m = re.search(r'March 31, (\d{4})', t)
            if m: fy = int(m.group(1))
        lines = lines_of(words)
        ax1 = sorted(w['x1'] for w in words if AMT.match(w['text']))
        bounds = []
        for a, b2 in zip(ax1, ax1[1:]):
            if b2 - a > 60: bounds.append(a + 4)
        bounds = bounds[:2]
        # Column boundaries: find x0 of amount-free starts. Use the '$' column header markers if present
        blocks = []  # list of (header or None, [lines])
        cur = []
        local_prac = section == 'Practitioners'
        for l in lines:
            txt = l['text'].strip()
            if 'SERVICES COMMISSION' in txt and re.search(r'\d{4}/\d{4}', txt):
                continue
            if re.fullmatch(r'(\d+\s+)?BRITISH COLUMBIA(\s+\d+)?', txt):
                continue
            low = txt.lower()
            sec = next((v for k, v in SECTIONS if low.startswith(k) and (k.startswith('payments') or len(low) < len(k) + 4)), None)
            is_caps_header = (re.fullmatch(r"[A-Z][A-Z ,&/()'-]+", txt) is not None and len(txt) > 4
                              and l['words'][0]['x0'] < W * 0.2 and not SKIP.search(txt))
            if sec:
                local_prac = sec == 'Practitioners'
            if sec or (is_caps_header and local_prac):
                blocks.append(cur); cur = []
                blocks.append(('HDR', txt, sec, l))
            else:
                cur.append(l)
        blocks.append(cur)
        for b in blocks:
            if isinstance(b, tuple):
                _, txt, sec, l = b
                if sec:
                    if sec == 'Practitioners': started = True
                    if not started: continue
                    if sec == 'TOTAL':
                        # amount on same line or following
                        section = 'TOTAL'
                        am = [w['text'] for w in l['words'] if AMT.match(w['text'])]
                        if am: total = parse_amount(am[-1])
                    else:
                        section = sec
                        profession = specialty = None
                    pending = ''
                else:
                    if txt in PROFESSIONS:
                        profession = PROFESSIONS[txt]
                        specialty = txt.title() if txt in ('MIDWIVES', 'OPTOMETRISTS', 'OSTEOPATHY') else None
                    else:
                        specialty = txt.title()
                    pending = ''
                continue
            if not started or not b: continue
            if section == 'TOTAL':
                for l in b:
                    am = [w['text'] for w in l['words'] if AMT.match(w['text'])]
                    if am and total is None: total = parse_amount(am[-1])
                continue
            # columns: thirds of the page
            cols = [[], [], []]
            open_name = [False, False, False]
            for l in b:
                buckets = [[], [], []]
                for w in l['words']:
                    c = sum(1 for x in bounds if w['x0'] > x)
                    buckets[c].append(w)
                for c in (1, 2):
                    bt = buckets[c]
                    if bt and all(DOTS.match(w['text']) or AMT.match(w['text']) for w in bt) and not open_name[c] \
                            and buckets[c - 1] and not any(AMT.match(w['text']) for w in buckets[c - 1]):
                        buckets[c - 1] += bt; buckets[c] = []
                for c in range(3):
                    if buckets[c]:
                        cols[c].append(' '.join(w['text'] for w in buckets[c]))
                        open_name[c] = not AMT.match(buckets[c][-1]['text'])
            for c in range(3):
                for txt in cols[c]:
                    if SKIP.search(txt.strip()):
                        continue
                    toks = txt.split()
                    if toks and AMT.match(toks[-1]):
                        name = clean_name(pending + ' ' + ' '.join(toks[:-1]))
                        pending = ''
                        if not name:
                            issues.append(('noname', pi, txt)); continue
                        rows.append({'fy': fy, 'section': section, 'profession': profession,
                                     'specialty': specialty, 'name': name, 'amount': parse_amount(toks[-1]),
                                     'page': pi + 1})
                    else:
                        pending = (pending + ' ' + txt).strip()
    return fy, rows, total, issues


PDF_DIR = sys.argv[1] if len(sys.argv) > 1 else 'pdfs'
OUT = sys.argv[2] if len(sys.argv) > 2 else 'parsed.json'
CACHE = os.environ.get('BB_CACHE', '.cache')

if __name__ == '__main__':
    os.makedirs(CACHE, exist_ok=True)
    out = {}
    for p in sorted(glob.glob(os.path.join(PDF_DIR, '*.pdf'))):
        fy, rows, total, issues = parse(p)
        s = sum(r['amount'] for r in rows)
        print(os.path.basename(p), fy, len(rows), round(s, 2), total, 'DIFF', round(s - (total or 0), 2), 'issues', len(issues))
        for i in issues[:5]: print('   ', i)
        out[fy] = {'rows': rows, 'total': total, 'file': os.path.basename(p)}
    json.dump(out, open(OUT, 'w'))
