#!/usr/bin/env python3
"""Зберегти, продовжити й об'єднати дослідження.
  research.py unpack rodovid.html folder/         дістати research.json і вирізки зі сторінки дерева або файлу даних JSON
  research.py digest research.json pidsumok.md    короткий підсумок для пам'яті проєкту
  research.py merge main.json branch.json -o out.json [--same main_id=branch_id] [--different main_id=branch_id]
merge нічого не вгадує: сумнівні збіги показує й чекає на рішення людини."""
import argparse, json, os, re, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from data import compress, read_page
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sp = ap.add_subparsers(dest='cmd', required=True)
x = sp.add_parser('unpack'); x.add_argument('html', help='сторінка дерева HTML або файл даних JSON'); x.add_argument('folder')
x = sp.add_parser('digest'); x.add_argument('src'); x.add_argument('out')
x = sp.add_parser('merge'); x.add_argument('main'); x.add_argument('branch'); x.add_argument('-o', '--out', required=True); x.add_argument('--same', action='append', default=[]); x.add_argument('--different', action='append', default=[])
a = ap.parse_args()
load = lambda f: json.load(open(f, encoding='utf-8'))
def save(d, f):
    os.makedirs(os.path.dirname(os.path.abspath(f)), exist_ok=True); json.dump(d, open(f, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
yr = lambda s: int(m[0]) if (m := re.search(r'\d{4}', s or '')) else None
ALIAS = {'стефан': 'степан', 'штефан': 'степан', 'антон': 'антін', 'антоній': 'антін', 'ганна': 'анна', 'федір': 'теодор', 'зофія': 'софія', 'йосиф': 'йосип', 'осип': 'йосип', 'грицько': 'григорій', 'гринько': 'григорій', 'миколай': 'микола', 'олексій': 'олекса', 'тетяна': 'татіяна', 'параска': 'параскева', 'іоан': 'іван', 'йоан': 'іван', 'катря': 'катерина', 'марина': 'марія'}
def norm(n): return ' '.join(ALIAS.get(w, w) for w in re.sub(r'\([^)]*\)|[’\'ʼ`]', '', n.lower().replace('ґ', 'г')).split())
def index(D):
    P = {p['id']: p for p in D['persons']}; ch = {}
    for p in D['persons']:
        for k in ('father', 'mother'):
            if p.get(k): ch.setdefault(p[k], []).append(p['id'])
    return P, ch
if a.cmd == 'unpack':
    d, n = compress(read_page(a.html), a.folder); save(d, os.path.join(a.folder, 'research.json')); print(f"Людей {len(d['persons'])}, записів {len(d['records'])}, вирізок {n}")
elif a.cmd == 'digest':
    D = load(a.src); P, ch = index(D); own = {q['id'] for r in D['records'] for q in r.get('people', []) if q.get('id') and re.match('дитина|наречен|помер', q.get('role', ''))}
    t = lambda i: f"{P[i]['name']}{' ' + P[i]['birth'] if P[i].get('birth') else ''} [{i}{', є запис' if i in own else ''}]"
    out = [f"# {D.get('title')}: стан дослідження", '', f"Місце: {D.get('place')}. Людей: {len(P)}, записів: {len(D['records'])}. Корінь дерева: {t(D['root'])}.", '', 'Прочитай перед новим пошуком. Повні дані й вирізки лежать у сторінці дерева: попроси людину додати її (або файл даних JSON) у чат і розпакуй `research.py unpack`.', '', '## Родини']
    fam = {}
    for p in D['persons']:
        if p.get('father') or p.get('mother'): fam.setdefault((p.get('father') or '', p.get('mother') or ''), []).append(p['id'])
    house = {}
    for r in D['records']:
        for q in r.get('people', []):
            if r.get('house') and q.get('id') and q.get('role') == 'дитина': house.setdefault((P[q['id']].get('father') or '', P[q['id']].get('mother') or ''), set()).add(r['house'])
    for k, c in fam.items(): out.append(f"- **{' + '.join(t(i) for i in k if i)}**{', буд. ' + ', '.join(sorted(house[k])) if k in house else ''}: " + '; '.join(t(i) for i in sorted(c, key=lambda i: yr(P[i].get('birth')) or 9999)))
    for r in D['records']:
        w = [q['id'] for q in r.get('people', []) if q.get('id') and q.get('role', '').startswith('нареч')]
        if r.get('type', '').startswith('шлюб') and len(w) == 2 and not any(set(w) == set(k) for k in fam): out.append(f"- Шлюб {r.get('date', '')}: {t(w[0])} + {t(w[1])}, спільних дітей ще не внесено")
    if any(p.get('candidate') for p in D['persons']): out += [f"- УВАГА, не доведено, що це шукана людина: {t(p['id'])}. {p['candidate']}" for p in D['persons'] if p.get('candidate')]
    sec = lambda h, L: out.extend(['', '## ' + h] + L) if L else None
    sec('Наступні кроки', ['- ' + (z if isinstance(z, str) else z['do'] + (f" ({z['solves']})" if z.get('solves') else '')) for z in D.get('steps', [])])
    sec('Уже переглянуто', [f"- {l['book']}, {l['years']}{', зображення ' + str(l['images']) if l.get('images') not in ('', '—', None) else ''}. Шукали: {l['looked_for']}. {l['result']}" for l in D.get('log', [])])
    sec('Ще не доведено', [f"- {h['h']}. Перевірити: {h['check']}" for h in D.get('hypotheses', [])])
    sec('Замовити в архіві', [f"- {c['ref']}: {'; '.join(c['find'])}" for c in D.get('archive', [])])
    sec('Питання', [f"- {q['q']} ({q.get('where', '')})" for q in D.get('questions', []) if not D.get('archive')])
    open(a.out, 'w', encoding='utf-8').write('\n'.join(out) + '\n'); print(f'{a.out}: {sum(map(len, out))} знаків')
else:
    A, B = load(a.main), load(a.branch); PA, CA = index(A); PB, CB = index(B)
    same = dict(reversed(z.split('=')) for z in a.same); diff = {tuple(z.split('=')) for z in a.different}
    for b, m in same.items():
        if b not in PB or m not in PA: sys.exit(f'--same {m}={b}: такої людини немає')
    names = lambda P, C, i: {norm(P[x]['name']) for x in [P[i].get('father'), P[i].get('mother')] + C.get(i, []) if x in P}
    def score(m, b):
        x, y = PA[m].get('birth', ''), PB[b].get('birth', '')
        if norm(PA[m]['name']) != norm(PB[b]['name']) or (m, b) in diff: return None
        if yr(x) and yr(y) and abs(yr(x) - yr(y)) > (0 if len(x) == len(y) == 10 else 2): return None
        kin = len(names(PA, CA, m) & names(PB, CB, b)); return 2 if (len(x) == 10 and x == y) or kin >= 2 else 1 if kin else 0
    # спершу впевнені збіги, потім батьки вже зіставлених людей; решту вирішує людина
    while True:
        n = len(same)
        for b, m in list(same.items()):
            for k in ('father', 'mother'):
                pb, pm = PB[b].get(k), PA[m].get(k)
                if pb and pm and pb not in same and pm not in same.values() and score(pm, pb) is not None: same[pb] = pm
        if len(same) == n:
            for b in PB:
                best = [m for m in PA if b not in same and m not in same.values() and score(m, b) == 2]
                if len(best) == 1: same[b] = best[0]; break
            if len(same) == n: break
    ask = []
    for b in PB:
        L = sorted(((score(m, b), m) for m in PA if b not in same and m not in same.values() and score(m, b) is not None), reverse=True)
        if L: ask.append((b, [m for _, m in L]))
    d = lambda P, i: f"{P[i]['name']}, {P[i].get('birth') or 'дата невідома'} ({i})"
    if ask:
        print('ПОТРІБНЕ РІШЕННЯ ЛЮДИНИ, файл не записано. Це ті самі люди?')
        for b, L in ask:
            for m in L: print(f'- у головному: {d(PA, m)} | у гілці: {d(PB, b)}   так: --same {m}={b}   ні: --different {m}={b}')
        if same: print('Уже зіставлено: ' + '; '.join(f'{d(PA, m)} = {b}' for b, m in same.items()))
        sys.exit(2)
    new = dict(same); used = set(PA)
    for b in PB:
        if b not in new:
            n, k = b, 2
            while n in used: n = f'{b}_{k}'; k += 1
            new[b] = n; used.add(n)
    clash, added = [], 0; PF = {p['id']: json.loads(json.dumps(p.get('facts', []))) for p in A['persons']}
    for b, p in PB.items():
        q = dict(p); [q.__setitem__(k, new.get(q[k], '')) for k in ('father', 'mother') if q.get(k)]
        if q.get('spouses'): q['spouses'] = [new[x] for x in q['spouses']]
        if b in same:
            t = PA[same[b]]
            for k, v in q.items():
                if k in ('id', 'name') or not v: continue
                if not t.get(k): t[k] = v
                elif k in ('birth', 'death', 'father', 'mother') and t[k] != v:
                    if k in ('birth', 'death') and str(v).startswith(str(t[k])): t[k] = v
                    elif not (k in ('birth', 'death') and str(t[k]).startswith(str(v))): clash.append(f"{t['name']}: {k} у головному {t[k]}, у гілці {v}")
                elif k in ('as_written', 'spouses'): t[k] += [w for w in v if w not in t[k]]
        else: q['id'] = new[b]; A['persons'].append(q); added += 1
    key = lambda r, f: (re.sub(r'\s', '', r['source'].get('ref', '')), r.get('date'), tuple(sorted(f(q['id']) for q in r.get('people', []) if q.get('id') and q.get('role') in ('дитина', 'наречений', 'наречена'))))
    have = {key(r, lambda i: i): r for r in A['records']}; rid = {}; ids = {r['id'] for r in A['records']}; nr = 0
    dst, sb = os.path.dirname(os.path.abspath(a.out)), os.path.dirname(os.path.abspath(a.branch)); os.makedirs(os.path.join(dst, 'crops'), exist_ok=True); sm = os.path.dirname(os.path.abspath(a.main))
    def crop(r, src, name):
        f = r.get('crop') and os.path.join(src, r['crop'])
        if f and os.path.isfile(f):
            to = os.path.join(dst, 'crops', name + '.jpg')
            if os.path.abspath(f) != to: shutil.copyfile(f, to)
            r['crop'] = f'crops/{name}.jpg'
    for r in A['records']: crop(r, sm, r['id'])
    for r in B['records']:
        r = json.loads(json.dumps(r)); k = key(r, lambda i: new[i]); old = have.get(k)
        if old and k[2]:
            rid[r['id']] = old['id']
            if not old.get('crop'): crop(r, sb, old['id']); old['crop'] = r.get('crop', ''); old.get('crop') or old.pop('crop')
            continue
        n, j = r['id'], 2
        while n in ids: n = f"{r['id']}_{j}"; j += 1
        rid[r['id']] = n; ids.add(n); crop(r, sb, n); r['id'] = n
        for q in r.get('people', []):
            if q.get('id'): q['id'] = new[q['id']]
        A['records'].append(r); nr += 1
    L = {(l['child'], l['parent']): l for l in A.get('links', [])}; PN = {p['id']: p for p in A['persons']}; rank = ['conflict', 'hypothesis', 'likely', 'proven']
    for l in B.get('links', []):
        c, p = new[l['child']], new[l['parent']]; rs = [rid[z] for z in l.get('records', [])]
        if p not in (PN[c].get('father'), PN[c].get('mother')): continue
        if (c, p) in L:
            t = L[c, p]; t['records'] += [z for z in rs if z not in t['records']]
            if rank.index(l['identity']) > rank.index(t['identity']): t['identity'], t['why'] = l['identity'], l.get('why', '')
        else: A.setdefault('links', []).append({**l, 'child': c, 'parent': p, 'records': rs})
    fr = lambda f: {**f, 'records': [rid[y] for y in f.get('records', []) if y in rid]}
    for b, p in PB.items():
        t = PN[new[b]]
        for k in ('birth_records', 'death_records'):
            if p.get(k) and (b not in same or t.get(k) == p[k]): t[k] = [rid[y] for y in p[k] if y in rid]
        if p.get('facts'):
            L0 = PF.get(new[b], []) if b in same else []; seen = {(f['type'], f.get('date') or f.get('value')) for f in L0}
            t['facts'] = L0 + [fr(f) for f in p['facts'] if (f['type'], f.get('date') or f.get('value')) not in seen]
    for k in ('changes', 'questions', 'hypotheses', 'archive', 'log', 'steps', 'finds', 'new'):
        for z in B.get(k, []):
            z = json.loads(json.dumps(z))
            if isinstance(z, str): z = {'do': z}
            if z.get('record'): z['record'] = rid.get(z['record'], '')
            if z.get('person'): z['person'] = new[z['person']]
            if z.get('r'): z['r'] = [rid[y] for y in z['r'] if y in rid]
            if z.get('records'): z['records'] = [rid[y] for y in z['records'] if y in rid]
            if z not in A.setdefault(k, []): A[k].append(z)
    for c in clash: A.setdefault('questions', []).append({'q': 'Розбіжність між гілками. ' + c, 'why': 'Дослідження дали різні дані', 'where': 'Звірити записи', 'status': 'відкрите'})
    save(A, a.out); print(f"{a.out}: людей {len(A['persons'])} (нових {added}, зіставлено {len(same)}), записів {len(A['records'])} (нових {nr})")
    for b, m in same.items(): print(f'  = {d(PA, m)} ← {b}')
    if clash: print('РОЗБІЖНОСТІ (лишено дані головного файлу):\n- ' + '\n- '.join(clash))
