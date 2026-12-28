#!/usr/bin/env python3
"""research.json -> сторінка дерева (HTML) і PDF для рідних, з тих самих даних.
  build_report.py research.json rodovid.html [--pdf istoriia.pdf] [--share] [--draft]
--share  версія для показу іншим: без живих людей, журналу, питань, гіпотез і змін
--draft  дозволити записи без вирізок (лише для проміжної перевірки)"""
import argparse, base64, glob, json, os, re, shutil, subprocess, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import expand, compress, is_doc, is_orig, living_ids, main, yr
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('src'); ap.add_argument('out'); ap.add_argument('--pdf'); ap.add_argument('--share', action='store_true'); ap.add_argument('--draft', action='store_true'); a = ap.parse_args()
D = json.load(open(a.src, encoding='utf-8')); BASE = os.path.dirname(os.path.abspath(a.src))
if D.get('version') == 2: D = compress(D)[0] if not any(isinstance(r.get('crop'), dict) for r in D['records']) else sys.exit('Це файл даних зі сторінки. Спершу: research.py unpack')
warn, err = [], []
P = {p['id']: p for p in D.get('persons', [])}; R = {r['id']: r for r in D.setdefault('records', [])}
if len(P) != len(D.get('persons', [])): err.append('Повторюються id осіб')
if len(R) != len(D['records']): err.append('Повторюються id записів')
if D.get('root') not in P: err.append(f"root «{D.get('root')}» немає серед осіб")
KIND = {'original': 3, 'index': 2, 'family': 1}; READ = {'sure': 3, 'unsure': 2, 'unread': 1}; IDN = ('proven', 'likely', 'hypothesis', 'conflict')
date_ok = lambda s: not s or re.fullmatch(r'~?\d{4}(-\d\d(-\d\d)?)?', s)
for p in P.values():
    for k in ('father', 'mother'):
        if p.get(k) and p[k] not in P: err.append(f"{p['name']}: {k} = {p[k]}, такої особи немає")
    for x in p.get('spouses', []):
        if x not in P or x == p['id']: err.append(f"{p['name']}: у spouses {x}, такої особи немає")
    for k in ('birth', 'death'):
        if not date_ok(p.get(k)): err.append(f"{p['name']}: дата «{p[k]}» має бути у вигляді 1899-04-12, 1899-04, 1899 або ~1899")
    for f in p.get('facts', []):
        if f.get('status', 'family') not in ('document', 'hypothesis', 'family', 'conflict'): err.append(f"{p['name']}, {f.get('type')}: невідомий status «{f['status']}»")
        bad = [x for x in f.get('records', []) if x not in R]
        if bad: err.append(f"{p['name']}, {f.get('type')}: немає запису {', '.join(bad)}")
        elif f.get('status') == 'document' and not any(is_doc(R[x]) for x in f.get('records', [])): err.append(f"{p['name']}, {f.get('type')}: позначено як документ, але документа немає")
        elif f.get('status') == 'document' and not any(is_orig(R[x]) for x in f['records']): f['status'] = 'hypothesis'; warn.append(f"{p['name']}, {f.get('type')}: є лише покажчик чи копія, тому показано як гіпотезу. Відкрий сам запис")
for r in R.values():
    s = r.setdefault('source', {}); n = f"Запис {r['id']}"
    if s.get('kind') not in KIND: err.append(f'{n}: source.kind має бути одним із {list(KIND)}'); s['kind'] = 'family'
    if r.get('reading') not in READ: err.append(f'{n}: reading має бути одним із {list(READ)}'); r['reading'] = 'unread'
    if not date_ok(r.get('date')): err.append(f"{n}: дата «{r['date']}» має бути у вигляді 1899-04-12, 1899-04, 1899 або ~1899")
    if r.get('uncertain') and r['reading'] == 'sure': warn.append(f'{n}: є непевні місця, тому прочитання показано як непевне'); r['reading'] = 'unsure'
    if s['kind'] == 'original' and not (s.get('ref') and s.get('viewed')): warn.append(f'{n}: оригінал без шифру або дати перегляду, статус знижено'); s['kind'] = 'index'
    if s['kind'] != 'family' and not s.get('url') and not D.get('demo'): warn.append(f'{n}: немає посилання на джерело')
    if s['kind'] == 'original' and not (isinstance(r.get('crop'), str) and r['crop'] and os.path.isfile(os.path.join(BASE, r['crop']))):
        if r.get('no_crop') or a.draft: warn.append(f'{n}: немає вирізки')
        else: err.append(f'{n}: немає вирізки зі скана. Додай файл у crop або поясни причину в no_crop (наприклад, «сайт не дає зберегти скан»)')
    for q in r.get('people', []):
        if q.get('id') and q['id'] not in P: err.append(f"{n}: особи {q['id']} немає")
        elif not q.get('id') and not q.get('name'): err.append(f'{n}: у списку людей хтось без id і без name')
        q.setdefault('role', '')
        if q.get('id') in P and is_doc(r) and r.get('date') and q['role'].startswith(('дитина', 'помер')):
            k = 'birth' if r.get('type') == 'народження' else 'death' if r.get('type', '').startswith('смерть') else None
            if k and P[q['id']].get(k) and P[q['id']][k] != r['date']: warn.append(f"{P[q['id']]['name']}: {k} у картці {P[q['id']][k]}, у записі {r['id']} {r['date']}. Постав дату із запису, а відкинуту збережи у facts")
for l in D.setdefault('links', []):
    n = f"Зв'язок {l.get('child')} – {l.get('parent')}"; l.setdefault('records', [])
    if l.get('identity') not in IDN: err.append(f'{n}: identity має бути одним із {list(IDN)}'); continue
    if any(x not in R for x in l['records']): err.append(f'{n}: згадано запис, якого немає'); continue
    if l.get('child') not in P or l.get('parent') not in (P[l['child']].get('father'), P[l['child']].get('mother')): err.append(f'{n}: не збігається з father/mother'); continue
    # Статус дорівнює найслабшій з трьох оцінок: джерело, прочитання, ототожнення
    best = max([KIND[R[x]['source']['kind']] if l.get('reading') == 'sure' else min(KIND[R[x]['source']['kind']], READ[R[x]['reading']]) for x in l['records']], default=1)
    if l['identity'] == 'proven' and best < 3: l['weak'] = True; warn.append(f"{P[l['child']]['name']} – {P[l['parent']]['name']}: ототожнення доведене, але джерело чи прочитання слабше, тому статус не «підтверджено»")
    if l['identity'] == 'proven' and not l.get('why'): warn.append(f"{P[l['child']]['name']} – {P[l['parent']]['name']}: підтверджено, але в why не пояснено, які ознаки збіглися")
for k in ('hypotheses', 'finds', 'changes', 'new'):
    for o in D.get(k, []):
        for x in o.get('records') or o.get('r') or [o.get('record')]:
            if x and x not in R: err.append(f'{k}: немає запису {x}')
        if k == 'new' and o.get('person') not in P: err.append(f"new: немає людини {o.get('person')}")
CAND = {i for i, p in P.items() if p.get('candidate')}
for o in D.get('changes', []):
    r = R.get(o.get('record')); hit = [P[i]['name'] for i in CAND if r and any(q.get('id') == i for q in r['people'])]
    if hit: err.append(f"changes, «{o.get('what')}»: ще не доведено, що {hit[0]} це шукана людина, тож виправляти дерево рано. Перенеси це в hypotheses, а в changes додай після підтвердження")
if CAND and not D.get('hypotheses'): err.append('Є людина з candidate, але в hypotheses не написано, що за, що проти й що це вирішить')
for p in P.values():
    for f in p.get('facts', []):
        a1, b1 = yr(str(f.get('value') or f.get('date') or '')), yr(p.get('birth'))
        if 'дата народження' in f.get('type', '') and a1 and b1 and abs(a1 - b1) > 5 and not p.get('candidate') and not f.get('resolved'): warn.append(f"{p['name']}: дати народження різняться на {abs(a1 - b1)} р. Не доведено, що це та сама людина, — додай candidate; доведено — постав у цьому факті resolved: true і поясни в note")
if any('невідом' in x.get('ref', '') for x in D.get('archive', [])) and not any('каталог' in (l.get('book', '') + l.get('looked_for', '')).lower() for l in D.get('log', [])): warn.append('Є книга з невідомим шифром, але в журналі не записано, у якому каталозі її шукали. Додай рядок у log: каталог, запит, що побачив')
for p in P.values():
    for k, lim in (('father', 80), ('mother', 55)):
        q = P.get(p.get(k)); b, c = yr(q.get('birth')) if q else None, yr(p.get('birth'))
        if b and c and not 14 <= c - b <= lim: warn.append(f"Дати не сходяться: {q['name']} ({b}) і дитина {p['name']} ({c})")
    if yr(p.get('birth')) and yr(p.get('death')) and not 0 <= yr(p['death']) - yr(p['birth']) <= 105: warn.append(f"Дати не сходяться: {p['name']}, {p['birth']} – {p['death']}")
state = {}
def loop(i):
    if state.get(i) == 1: err.append(f"{P[i]['name']}: людина виявилася власним предком"); return
    if state.get(i): return
    state[i] = 1
    for k in ('father', 'mother'):
        if P[i].get(k) in P: loop(P[i][k])
    state[i] = 2
sys.setrecursionlimit(10000); [loop(i) for i in P]
if err: print('ПОМИЛКИ, файл не зібрано:\n- ' + '\n- '.join(dict.fromkeys(err))); sys.exit(1)
live = living_ids(D); X = expand(D, BASE); names = {i: p['name'] for i, p in P.items()}
if a.share:
    X['share'] = True; gone = {r['id'] for r in X['records'] if any(q.get('id') in live for q in r['people'])}
    for k in ('changes', 'questions', 'hypotheses', 'steps', 'archive', 'log', 'new'): X[k] = []
    X['records'] = [r for r in X['records'] if r['id'] not in gone and is_doc(r)]; have = {r['id'] for r in X['records']}
    for n, p in enumerate(X['persons']):
        if p['id'] in live: X['persons'][n] = {'id': p['id'], 'name': 'Жива особа', 'sex': p.get('sex', ''), 'birth': '', 'death': '', 'living': True, 'father': p.get('father', ''), 'mother': p.get('mother', ''), 'spouses': p.get('spouses', []), 'facts': []}
        else:
            for f in p['facts']:
                f['records'] = [x for x in f['records'] if x in have]
                if f['status'] == 'document' and not f['records']: f['status'] = 'family'
    for l in X['links']:
        l['records'] = [x for x in l['records'] if x in have]
        if l['child'] in live: l.pop('why', None)
    X['finds'] = [f for f in X['finds'] if not set(f.get('r', [])) & gone]
    for f in X['finds']: f['r'] = [x for x in f.get('r', []) if x in have]
AS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets'); rd = lambda n: open(os.path.join(AS, n), encoding='utf-8').read()
def fonts():
    css = ''
    for f, u in (('inter-cyr', 'U+0301,U+0400-045F,U+0490-0491,U+04B0-04B1,U+2116'), ('inter-lat', 'U+0000-00FF,U+2000-206F,U+2190-2193,U+2212'), ('inter-ext', 'U+0100-017F,U+1E00-1E9F')):
        css += '@font-face{font-family:Inter;font-weight:200 800;src:url(data:font/woff2;base64,%s);unicode-range:%s}' % (base64.b64encode(open(os.path.join(AS, 'fonts', f + '.woff2'), 'rb').read()).decode(), u)
    return css
js = json.dumps(X, ensure_ascii=False).replace('<', '\\u003c'); title = X['title'].replace('&', '&amp;').replace('<', '&lt;')
page = lambda css, body, code: f'<!DOCTYPE html><html lang="uk"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title}</title><style>{fonts()}{css}</style></head><body>{body}{code}</body></html>'
out = page('body{margin:0}' + rd('result.css'), '<div id="res"></div>', f"<!-- Зібрано skill «Досліди свій рід», версія 1.18 --><script>const D={js};\nconst SKV='1.18';\n{rd('engine.js')}\nResult(document.getElementById('res'));</script>")
if a.share:
    plain = json.dumps({**X, 'records': [{**r, 'crop': ''} for r in X['records']]}, ensure_ascii=False).lower()
    for i in sorted((i for i in P if i not in live), key=lambda i: -len(names[i])): plain = plain.replace(names[i].lower(), ' ')  # тезки, які вже померли
    leak = [names[i] for i in live if len(names[i].split()) > 1 and names[i].lower() in plain]
    if leak: print('ЗУПИНЕНО: у тексті лишилися імена живих людей: ' + '; '.join(leak) + '. Прибери їх із назви, приміток чи пояснень.'); sys.exit(1)
open(a.out, 'w', encoding='utf-8').write(out)
print(f"{a.out}: людей {len(X['persons'])}, записів {len(X['records'])}, розмір {len(out.encode()) // 1024} КБ")
def pdf(dst):
    """PDF робить перше, що знайдеться: Chrome/Chromium, Playwright, WeasyPrint."""
    tmp = tempfile.mkdtemp(); src = os.path.join(tmp, 'book.html'); dst = os.path.abspath(dst); code = f"const D={js};\n{rd('engine.js')}\n{rd('book.js')}"
    open(src, 'w', encoding='utf-8').write(page(rd('book.css'), '<div id="b"></div>', f'<script>{code}</script>')); fine = lambda: os.path.isfile(dst) and os.path.getsize(dst) > 5000
    if os.path.isfile(dst): os.remove(dst)
    bins = [shutil.which(n) for n in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser', 'chrome')] + sorted(glob.glob(os.path.expanduser('~/.cache/ms-playwright/chromium*/chrome-linux*/*')) + glob.glob('/opt/pw-browsers/chromium*/chrome-linux*/*')) + ['/Applications/Google Chrome.app/Contents/MacOS/Google Chrome']
    for b in bins:
        if b and os.path.isfile(b) and os.access(b, os.X_OK) and re.search('chrom|headless', os.path.basename(b), re.I) and 'sandbox' not in b and 'crashpad' not in b:
            try: subprocess.run([b, '--headless', '--no-sandbox', '--disable-gpu', '--no-pdf-header-footer', f'--user-data-dir={tmp}/prof', '--virtual-time-budget=5000', '--print-to-pdf=' + dst, 'file://' + src], capture_output=True, timeout=120)
            except Exception: pass
            if fine(): return 'готовий'
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(); g = b.new_page(); g.goto('file://' + src); g.wait_for_timeout(500); g.pdf(path=dst, prefer_css_page_size=True, print_background=True); b.close()
        if fine(): return 'готовий'
    except Exception: pass
    node = shutil.which('node'); static = None
    if node:
        open(tmp + '/b.js', 'w', encoding='utf-8').write("const B0={innerHTML:''},document={getElementById:()=>B0};\n" + code + "\nprocess.stdout.write(B0.innerHTML)")
        r = subprocess.run([node, tmp + '/b.js'], capture_output=True, text=True, encoding='utf-8')
        if r.returncode == 0 and r.stdout: static = page(rd('book.css'), f'<div id="b">{r.stdout}</div>', '')
    if static:  # WeasyPrint не розуміє unicode-range і не бере стилі сторінки для SVG, тому окремі назви шрифтів і стилі всередині віяла
        n = iter(('IC', 'IL', 'IE')); wp = re.sub(r'font-family:Inter;', lambda m: f'font-family:{next(n)};', static).replace('Inter,sans-serif', 'IL,IC,IE,sans-serif').replace('9pt Inter', '9pt IL')
        wp = re.sub(r' textLength="[^"]*" lengthAdjust="[^"]*"', '', wp)
        css = rd('book.css'); wp = wp.replace('<defs>', '<style>text{font-family:IL,IC,IE}' + css[css.index('.seg path'):] + '</style><defs>')
        try: import weasyprint
        except ImportError: subprocess.run([sys.executable, '-m', 'pip', 'install', '-q', '--break-system-packages', 'weasyprint'], capture_output=True)
        try:
            import weasyprint; weasyprint.HTML(string=wp).write_pdf(dst)
            if fine(): return 'готовий (WeasyPrint)'
        except Exception: pass
    alt = re.sub(r'\.pdf$', '', dst) + '_dlia_druku.html'; open(alt, 'w', encoding='utf-8').write(static or open(src, encoding='utf-8').read())
    return f'тут не вдалося зробити. Замість нього {alt}: людина відкриває його в браузері й вибирає «Друк», «Зберегти як PDF»'
if a.pdf: print(f'{a.pdf}: {pdf(a.pdf)}')
if len(out) > 20e6: warn.append('Файл понад 20 МБ, його може не вдатися додати в чат. Час розділити дерево на два файли, наприклад татів і мамин бік')
if len(P) > 250: warn.append('Понад 250 людей: не вмикай усі бічні гілки одразу, шукай людину за іменем')
if a.share: print('Імена, які побачать інші: ' + '; '.join(names[i] for i in P if i not in live))
if warn: print('ПОПЕРЕДЖЕННЯ:\n- ' + '\n- '.join(dict.fromkeys(warn)))
