"""Спільні правила даних. Робочий research.json короткий: вирізки це файли, дати й шлюби з записів не дублюються.
expand() додає факти, статуси й вбудовує вирізки для сторінки; compress() робить навпаки."""
import base64, datetime, io, json, os, re
AUTO = {'links': 'z', 'changes': 'v', 'hypotheses': 'h', 'questions': 'q', 'steps': 'k', 'archive': 'a', 'log': 'j', 'finds': 'n'}
YEAR = datetime.date.today().year
yr = lambda s: int(m[0]) if (m := re.search(r'\d{4}', s or '')) else None
is_doc = lambda r: (r.get('source') or {}).get('kind') != 'family'
is_orig = lambda r: (r.get('source') or {}).get('kind') == 'original'  # рядок покажчика чи чужа база факту не доводить
main = lambda r, i: any(q.get('id') == i and re.match('дитина|наречен|помер', q.get('role', '')) for q in r.get('people', []))
def living_ids(d):
    """Хто може бути живим: немає смерті й народження пізніше ніж 100 років тому (або рік невідомий і не виводиться з дітей)."""
    est = {p['id']: yr(p.get('birth')) for p in d['persons']}
    for _ in range(12):
        for c in d['persons']:
            for k in ('father', 'mother'):
                q = c.get(k)
                if q in est and est[c['id']] and (est[q] is None or est[q] > est[c['id']] - 14): est[q] = est[c['id']] - 14
    return {p['id'] for p in d['persons'] if (bool(p['living']) if 'living' in p else not p.get('death') and (est[p['id']] is None or est[p['id']] > YEAR - 100))}
def _img(fp):
    raw = open(fp, 'rb').read(); mime = 'image/png' if raw[:4] == b'\x89PNG' else 'image/jpeg'
    try:
        from PIL import Image
        im = Image.open(io.BytesIO(raw))
        if im.width > 3200 or len(raw) > 600000 or im.format not in ('JPEG', 'PNG'):  # менші файли не перетискаємо
            im = im.convert('RGB'); im.thumbnail((2400, 3000)); b = io.BytesIO(); im.save(b, 'JPEG', quality=82); raw, mime = b.getvalue(), 'image/jpeg'
    except ImportError: pass
    return {'name': os.path.basename(fp), 'mime': mime, 'data': base64.b64encode(raw).decode()}
def _auto(d, own, ext, note, key):
    R = {r['id']: r for r in d['records']}; rs = own or (ext if key == 'death' else [])
    if any(x in R and is_orig(R[x]) for x in rs): return 'document'
    return 'hypothesis' if own or ext or note else 'family'
def _facts(d, p):
    """Факти, що виводяться із записів: народження, смерть, шлюби, будинки."""
    i, F = p['id'], []; mine = [r for r in d['records'] if is_doc(r) and main(r, i)]
    def add(t, status, recs, note='', **k): F.append({'type': t, **k, 'status': status, 'records': recs, **({'note': note} if note else {})})
    for key, t in (('birth', 'народження'), ('death', 'смерть')):
        if p.get(key):
            rs = [r['id'] for r in mine if r.get('type', '').startswith(t)]; ext, note = p.get(key + '_records', []), p.get(key + '_note', '')
            add(t, p.get(key + '_status') or _auto(d, rs, ext, note, key), rs or ext, note, date=p[key])
    for r in mine:
        if r.get('type') == 'шлюб' and r.get('date'): add('шлюб', 'document' if is_orig(r) else 'hypothesis', [r['id']], date=r['date'])
    for v in dict.fromkeys(str(r['house']) for r in mine if r.get('house')):
        rs = [r for r in mine if str(r.get('house', '')) == v]; add('будинок', 'document' if any(map(is_orig, rs)) else 'hypothesis', [r['id'] for r in rs], value=v)
    return F
def expand(d, base='.'):
    d = json.loads(json.dumps(d)); live = living_ids(d)
    d = {'schema': 'doslidy-svii-rid', 'version': 2, 'updated': datetime.date.today().isoformat(), **{k: v for k, v in d.items() if k not in ('schema', 'version', 'updated')}}
    d.setdefault('place', '')
    for r in d['records']:
        for k in ('type', 'date', 'place', 'transcription', 'translation'): r.setdefault(k, '')
        r.setdefault('people', []); c = r.pop('crop', None); fp = os.path.join(base, c) if isinstance(c, str) and c else ''
        if isinstance(c, dict): r['crop'] = c
        elif fp and os.path.isfile(fp): r['crop'] = _img(fp)
    for p in d['persons']:
        p.setdefault('birth', ''); p.setdefault('death', ''); p['living'] = p['id'] in live
        p['facts'] = [{'status': 'family', 'records': [], **f} for f in p.get('facts', [])] + _facts(d, p)
        for k in ('birth', 'death'):
            for s in ('_note', '_records', '_status'): p.pop(k + s, None)
    for k, pre in AUTO.items():
        d[k] = [{'do': o} if isinstance(o, str) else o for o in d.get(k) or []]
        for n, o in enumerate(d[k], 1): o.setdefault('id', f'{pre}{n}')
    d['new'] = d.get('new') or []
    return d
def compress(d, folder=None):
    """Дані зі сторінки -> робочий research.json. З folder вирізки стають файлами в crops/."""
    d = json.loads(json.dumps(d)); n = 0
    for k in ('schema', 'version', 'updated'): d.pop(k, None)
    for r in d['records']:
        c = r.get('crop')
        if isinstance(c, dict):
            r['crop'] = f"crops/{re.sub(r'[^A-Za-z0-9_-]', '_', r['id'])}.{'png' if c.get('mime') == 'image/png' else 'jpg'}"
            if folder and c.get('data'):
                os.makedirs(os.path.join(folder, 'crops'), exist_ok=True); open(os.path.join(folder, r['crop']), 'wb').write(base64.b64decode(c['data'])); n += 1
    for p in d['persons']:
        keep, seen = [], set()
        for f in p.get('facts', []):
            t = f['type']; key = {'народження': 'birth', 'смерть': 'death'}.get(t)
            if key and key not in seen and f.get('date') == p.get(key):
                seen.add(key); own = [r['id'] for r in d['records'] if is_doc(r) and main(r, p['id']) and r.get('type', '').startswith(t)]; ext = [x for x in f.get('records', []) if x not in own]
                if f.get('note'): p[key + '_note'] = f['note']
                if ext: p[key + '_records'] = ext
                auto = _auto(d, own, ext, f.get('note'), key)
                if f['status'] != auto and not (f['status'] == 'document' and auto == 'hypothesis'): p[key + '_status'] = f['status']  # версія 9 зараховувала покажчик як документ
            elif t in ('шлюб', 'будинок') and f['status'] in ('document', 'hypothesis') and f.get('records') and not f.get('note') and all(any(r['id'] == x and main(r, p['id']) for r in d['records']) for x in f['records']): pass
            else: f.pop('id', None); keep.append(f)
        p.pop('facts', None)
        if keep: p['facts'] = keep
        lv = p.pop('living', None)
        if lv is not None and lv != (p['id'] in living_ids({'persons': [{k: v for k, v in q.items() if k != 'living'} for q in d['persons']]})): p['living'] = lv
    for k, pre in AUTO.items():
        for o in d.get(k, []):
            if re.fullmatch(pre + r'\d+', str(o.get('id', ''))): del o['id']
        if not d.get(k): d.pop(k, None)
    for k in ('links', 'log', 'questions', 'hypotheses'): d.setdefault(k, [])
    return d, n
def read_page(path):
    """Дістати дані зі сторінки дерева (нової чи старої) або з файлу даних JSON. Повертає розгорнуті або старі дані з вбудованими вирізками."""
    s = open(path, encoding='utf-8').read()
    if s.lstrip()[:1] == '{': return json.loads(s)
    m = re.search(r'<script type="application/json" id="data">(.*?)</script>', s, re.S)  # версії до 8
    if m:
        o = json.loads(m[1]); raw = o.get('raw')
        if not raw: raise SystemExit('У цій сторінці немає даних дослідження: вона зібрана для показу іншим (--share). Попроси повну версію')
        for r in raw['records']:
            im = (o['records'].get(r['id']) or {}).get('img') or ''
            if im.startswith('data:image'): r['crop'] = {'name': r['id'] + '.jpg', 'mime': im[5:].split(';')[0], 'data': im.split(',', 1)[1]}
        return raw
    i = s.find('const D={')
    if i < 0: raise SystemExit('Не бачу даних дослідження в цьому файлі. Потрібна сторінка дерева (HTML) або файл даних (JSON)')
    d = json.JSONDecoder().raw_decode(s[i + 8:])[0]
    if d.get('share'): raise SystemExit('Ця сторінка зібрана для показу іншим (--share), частину даних у ній прибрано. Попроси повну версію')
    return d
