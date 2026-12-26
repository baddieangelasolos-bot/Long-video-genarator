#!/usr/bin/env python3
"""Live check of the free models with the repository's own keys (workflow 'model-check', started by hand; 26 Dec 2026).
Lists what each provider really serves for free and gives every candidate two small tasks:
  vision: read shirt names and numbers from a contact sheet laid out like the labelling step's (score out of 16)
  text:   group clip rows of two goals into moments like the grouping step (PASS / FAIL)
Results are printed and published as run annotations. No key or secret is ever printed."""
import json
import os
import random
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, '..', 'scripts'))
import free_providers as FP            # noqa: E402
import gemini_router as G              # noqa: E402
import shot_events as se               # noqa: E402

SKIP = ('lyria', 'safety', 'guard', 'whisper', 'orpheus', 'tts', 'embed', 'toolcall', 'code', 'laguna', 'auto', 'openrouter/', 'stealth')
PEOPLE = [('YAMAL', 19), ('MESSI', 10), ('RONALDO', 7), ('NEYMAR', 11), ('YAMAL', 19), ('PEDRI', 8), ('OLMO', 20), ('YAMAL', 19)]
OUT = []


def say(line):
    OUT.append(line)
    print(line, flush=True)


def sheet():
    """8 rows x 4 frames of 256x144 like pipeline/shots2.py; each frame holds a small shirt with a name and number."""
    random.seed(5)
    try:
        font = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 13)
    except OSError:
        font = ImageFont.load_default()
    im = Image.new('RGB', (170 + 4 * 256, 8 * 144))
    d = ImageDraw.Draw(im)
    for r, (name, num) in enumerate(PEOPLE):
        y = r * 144
        d.text((4, y + 6), f's01_{r:03d}', fill=(255, 255, 0), font=font)
        for j in range(4):
            x = 170 + j * 256
            d.rectangle([x, y, x + 254, y + 142], fill=(30, 110 + random.randrange(50), 40))
            sx, sy = x + 70 + random.randrange(70), y + 30
            d.rectangle([sx, sy, sx + 62, sy + 80], fill=(150, 20, 60))
            d.text((sx + 31, sy + 14), name, fill=(255, 230, 90), font=font, anchor='mm')
            d.text((sx + 31, sy + 44), str(num), fill=(255, 230, 90), font=font, anchor='mm')
    p = tempfile.mktemp(suffix='.jpg')
    im.save(p, quality=82)
    return p


VISION = ('The image is a contact sheet; each ROW is one clip with its id written on the left. For every row read the name and the '
          'number printed on the shirt. Answer ONLY JSON: {"rows":[{"id":"s01_000","name":"...","number":0}]}')


def score_vision(text):
    rows = {str(x.get('id')): x for x in json.loads(G.json_text(text))['rows']}
    s = 0
    for r, (name, num) in enumerate(PEOPLE):
        x = rows.get(f's01_{r:03d}', {})
        s += str(x.get('name', '')).upper().strip() == name
        s += str(x.get('number', '')).strip() == str(num)
    return f'{s}/16'


def text_task():
    spec = [('wide', 'wide', False, 'attack down the right'), ('goal', 'medium', False, 'shot goes into the net'),
            ('celebration', 'close', False, 'scorer celebrates'), ('goal', 'close', True, 'replay of the goal'),
            ('wide', 'wide', False, 'kick off, open play'), ('duel_1v1', 'medium', False, 'takes on a defender'),
            ('goal', 'wide', False, 'second goal from distance'), ('celebration', 'medium', False, 'team celebrates')]
    rows, labels = [], {}
    for i, (typ, view, replay, moment) in enumerate(spec):
        rid = f's01_{i:03d}'
        t = i * 4.0 + (20.0 if i >= 4 else 0)
        rows.append({'id': rid, 's': t, 'e': t + 3.5})
        labels[rid] = (typ, 4, {'view': view, 'replay': replay, 'moment': moment})
    return rows, se.group_prompt('s01', rows, labels)


def score_text(text, rows):
    g = se.parse_groups(G.json_text(text), rows)
    of = {i: n for n, grp in enumerate(g) for i in grp}
    ok = len(of) == 8 and of['s01_001'] == of['s01_002'] == of['s01_003'] and of['s01_006'] == of['s01_007'] != of['s01_001']
    return 'PASS' if ok else 'FAIL'


def one(provider, model, kind, img, rows, prompt):
    t = time.time()
    try:
        r = FP.request(provider, model, VISION if kind == 'vision' else prompt, [img] if kind == 'vision' else (), timeout=120)
        if r.status_code != 200:
            return f'{kind} HTTP {r.status_code}'
        txt = FP.text_of(r)
        res = score_vision(txt) if kind == 'vision' else score_text(txt, rows)
        return f'{kind} {res} {time.time() - t:.0f}s'
    except Exception as e:                                   # noqa: BLE001 - reported, never fatal
        return f'{kind} {type(e).__name__} {time.time() - t:.0f}s'


def is_free_kilo(m):
    p = m.get('pricing') or {}
    try:
        zero = float(p.get('prompt', 1)) == 0 and float(p.get('completion', 1)) == 0
    except (TypeError, ValueError):
        zero = False
    return zero or str(m.get('id', '')).endswith(':free') or bool(m.get('isFree'))


def check(provider, img, rows, prompt):
    if not FP.key(provider):
        say(f'{provider}: NO KEY (secret not found under the expected names)')
        return
    try:
        models = FP.list_models(provider)
    except Exception as e:                                   # noqa: BLE001
        say(f'{provider}: model list failed: {type(e).__name__} {str(e)[:120]}')
        return
    if provider == 'kilo':
        models = [m for m in models if is_free_kilo(m)]
    say(f'{provider} serves: ' + ', '.join(sorted(str(m.get('id')) for m in models)))
    todo = [m for m in models if not any(k in str(m.get('id', '')).lower() for k in SKIP)]

    def test(m):
        mid = str(m['id'])
        mods = (m.get('architecture') or {}).get('input_modalities') or m.get('input_modalities') or []
        vision = 'image' in mods or (provider == 'groq' and 'qwen' in mid)
        res = [one(provider, mid, 'vision', img, rows, prompt)] if vision else ['no image input']
        if provider == 'groq':
            time.sleep(7)                                    # free plan: 10 requests a minute
        res.append(one(provider, mid, 'text', img, rows, prompt))
        if provider == 'groq':
            time.sleep(7)
        return f'{provider}:{mid} | ' + ' | '.join(res)
    with ThreadPoolExecutor(max_workers=1 if provider == 'groq' else 4) as ex:
        for line in ex.map(test, todo):
            say(line)


def check_gemini(rows, prompt):
    ids = G.discover()
    say('gemini serves: ' + ', '.join(sorted(m for m in ids if m.startswith(('gemini-', 'gemma-4')) and not G.EXCLUDE.search(m))))
    for m in [x for x in ids if 'helium' in x]:              # one small request per Helium id (free daily quota)
        t = time.time()
        try:
            res = score_text(G._call(m, prompt, [], True, 120), rows)
        except Exception as e:                               # noqa: BLE001
            res = str(e)[:90]
        say(f'{m} | text {res} {time.time() - t:.0f}s')


def chain_gaps():
    """Which models named in the chains are not on offer right now (free lists change: update the chains when they do)."""
    served = {m for m in G.discover()}
    for p in FP.BASES:
        try:
            served |= {f'{p}:{m["id"]}' for m in FP.list_models(p) if p == 'groq' or is_free_kilo(m)}
        except Exception:                                    # noqa: BLE001 - already reported above
            pass
    named = dict.fromkeys(m for c in G.CHAINS.values() for m in c if m not in G.OLD)
    say('named in a chain but not served now: ' + (', '.join(m for m in named if m not in served) or 'none'))


def main():
    img = sheet()
    rows, prompt = text_task()
    say('keys: ' + ', '.join(f'{n} {"yes" if os.environ.get(n + "_API_KEY", "").strip() else "NO"}' for n in ('GEMINI', 'GROQ', 'KILO')))
    check_gemini(rows, prompt)
    for p in ('groq', 'kilo'):
        check(p, img, rows, prompt)
    chain_gaps()
    body = '%0A'.join(x.replace('%', '%25') for x in OUT)
    for i in range(0, len(body), 40000):
        print(f'::notice title=model-check {i // 40000 + 1}::{body[i:i + 40000]}', flush=True)


if __name__ == '__main__':
    main()
