#!/usr/bin/env python3
"""GEDCOM -> research.json (оригінал не змінюється).  gedcom_import.py tree.ged research.json [--root "Ім'я Прізвище"]"""
import argparse, json, os, re
a = argparse.ArgumentParser(description=__doc__); a.add_argument('ged'); a.add_argument('out'); a.add_argument('--root')
a.add_argument('--force', action='store_true', help='перезаписати наявний файл'); a = a.parse_args()
if os.path.exists(a.out) and not a.force: raise SystemExit(f'{a.out} уже існує. Щоб не втратити дослідження, оберіть іншу назву')
raw = open(a.ged, 'rb').read()
for enc in ('utf-8-sig', 'utf-16', 'cp1251'):
    try: txt = raw.decode(enc); break
    except UnicodeError: pass
else: raise SystemExit('Невідоме кодування GEDCOM')
MON = {m: i+1 for i, m in enumerate('JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC'.split())}
def date(s):
    s = s.upper(); y = re.search(r'\b(\d{4})\b', s)
    if not y: return ''
    m = re.search(r'\b(?:(\d{1,2}) )?([A-Z]{3}) \d{4}', s); exact = not re.search(r'ABT|EST|CAL|BEF|AFT|BET|FROM', s)
    if m and m[2] in MON and exact: return f'{y[1]}-{MON[m[2]]:02d}' + (f'-{int(m[1]):02d}' if m[1] else '')
    return y[1] if exact else '~' + y[1]
recs, cur, ev = {}, None, None
for line in txt.splitlines():
    m = re.match(r'\s*(\d+)\s+(?:(@[^@]+@)\s+)?(\w+)\s?(.*)', line)
    if not m: continue
    lv, xid, tag, val = int(m[1]), m[2], m[3], m[4].strip()
    if lv == 0: cur = recs.setdefault(xid, {'tag': tag, 'chil': [], 'src': False}) if xid else None; ev = None
    elif cur is None: continue
    elif lv == 1:
        ev = tag
        if tag == 'CHIL': cur['chil'].append(val)
        elif tag == 'DEAT': cur['dead'] = True
        elif tag == 'NAME': cur.setdefault('NAME', val)
        elif tag in ('SEX', 'HUSB', 'WIFE'): cur[tag] = val
    if tag == 'SOUR' and lv >= 1: cur['src'] = True
    if lv == 2 and tag == 'DATE' and ev in ('BIRT', 'DEAT'): cur.setdefault(ev, date(val))
ids = {x: f'p{i+1}' for i, x in enumerate(k for k, r in recs.items() if r['tag'] == 'INDI')}
P = {}
for x, i in ids.items():
    r = recs[x]; p = {'id': i, 'name': re.sub(r'\s+', ' ', r.get('NAME', 'Невідоме ім\'я').replace('/', ' ')).strip(), 'sex': r.get('SEX', '').lower(), 'birth': r.get('BIRT', ''), 'death': r.get('DEAT', '')}
    if r.get('dead'): p['living'] = False
    P[i] = p
links, nosrc = [], 0
for r in recs.values():
    if r['tag'] != 'FAM': continue
    if not r['chil'] and r.get('HUSB') in ids and r.get('WIFE') in ids: P[ids[r['HUSB']]].setdefault('spouses', []).append(ids[r['WIFE']])
    for c in r['chil']:
        for role, k in (('father', 'HUSB'), ('mother', 'WIFE')):
            if c in ids and r.get(k) in ids:
                ci, pi = ids[c], ids[r[k]]
                if role in P[ci]: print(f'! {P[ci]["name"]}: у GEDCOM кілька варіантів ({role}), узято перший'); continue
                P[ci][role] = pi; src = r['src'] or recs[c]['src']; nosrc += not src
                links.append({'child': ci, 'parent': pi, 'records': [], 'identity': 'hypothesis', 'why': 'З GEDCOM, ' + ('є посилання на джерело, треба відкрити' if src else 'без джерела')})
root = None
if a.root:
    hit = [p for p in P.values() if a.root.lower() in p['name'].lower()]
    if len(hit) != 1: print(f'! «{a.root}»: знайдено {len(hit)}. ' + '; '.join(f'{p["id"]} {p["name"]} {p["birth"]}' for p in hit[:10]))
    if hit: root = hit[0]['id']
root = root or next(iter(P), None)
if not root: raise SystemExit('У файлі немає осіб')
json.dump({'title': 'Моє дослідження роду', 'place': '', 'root': root, 'persons': list(P.values()), 'records': [], 'links': links, 'changes': [], 'questions': [], 'log': []}, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'Осіб: {len(P)}; зв\'язків: {len(links)}, з них без джерела: {nosrc}; корінь: {P[root]["name"]} ({root})')
