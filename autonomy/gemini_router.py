#!/usr/bin/env python3
"""Model fallback router for the runner: one ordered chain per step (CHAINS), over Gemini, Groq and Kilo Gateway (26 Dec 2026).
Gemini ids are discovered from the API (names are never trusted); 'groq:<id>' / 'kilo:<id>' entries are used only when that
provider's key is set. Fails over on quota/rate/server errors. Never raises; returns (None,None) if every tier fails.
Every failover is recorded in EVENTS so the Mechanic can put it in the alert email.
The chains are documented in docs/FALLBACK_CHAINS.md: change both together (tests/test_fallback_chains.py checks it).
The planner's chain is separate: scripts/script_planner.py, MODEL_FALLBACK_CHAIN.
A Gemini model Google lists that no chain names is tried after the chain (newest first), paid-only models last.
Gemma models get no JSON mode (Google refuses it for them): the JSON is read out of their text answer."""
import os, re, json, time, base64
import requests
BASE=os.environ.get('GEMINI_API_BASE','https://generativelanguage.googleapis.com/v1beta')
import free_providers as FP
FLASH=['gemini-3.8-flash','gemini-3.7-flash','gemini-3.6-flash']
LITE=['gemini-3.5-flash-lite','gemini-3.1-flash-lite']
GEMMA=['gemma-4-31b-it','gemma-4-26b-a4b-it']
LATEST=['gemini-flash-latest','gemini-flash-lite-latest']
OLD=['gemini-2.5-flash','gemini-2.5-pro','gemini-2.5-flash-lite']   # listed by Google but answer 404 on this key: kept at the very end
BRAINS=['gemini-4-helium','gemini-4-hydrogen']                      # about 20 free requests a day: the planner needs them
QWEN='groq:qwen/qwen3.8-27b'
OSS='groq:openai/gpt-oss-120b'
OSS_SMALL='groq:openai/gpt-oss-20b'
PARTICLE='kilo:particle-ai/particle-1:free'
NEMOTRON_VL='kilo:nvidia/nemotron-3.5-super-vl:free'
NEMOTRON_OMNI='kilo:nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free'
SOLAR='kilo:upstage/solar-mini-4-5-free'
CHAINS={
 # who is the player (up to 6 contact sheets a run): best eyes first
 'identify':FLASH+['gemini-3.5-flash','gemini-3-flash-preview',QWEN]+LITE+[PARTICLE]+GEMMA+[NEMOTRON_VL]+LATEST+BRAINS+OLD,
 # shot labelling (about 55 sheets a run): good models first, then the ones with big daily limits; the brain's models last
 'vision':FLASH+['gemini-3-flash-preview','gemini-3.5-flash']+LITE+[QWEN,PARTICLE]+GEMMA+[NEMOTRON_VL]+LATEST+BRAINS+OLD,
 # grouping rows into moments (text, one call per source; Groq is skipped for a source too long for its 8K tokens/minute)
 'json':FLASH[:2]+[OSS,'gemini-3.6-flash','gemini-3.5-flash','gemini-3-flash-preview']+LITE+[QWEN,OSS_SMALL,NEMOTRON_VL,SOLAR,NEMOTRON_OMNI]+GEMMA+LATEST+BRAINS+OLD,
 # the Mechanic reading a failed stage (at most 3 calls a run): strongest reasoning first
 'reason':BRAINS+FLASH[:2]+[OSS,'gemini-3.6-flash',PARTICLE,'gemini-3.5-flash','gemini-3-flash-preview',QWEN]+LITE+[OSS_SMALL,NEMOTRON_VL,NEMOTRON_OMNI,SOLAR]+GEMMA+LATEST+OLD,
 # watching the reference video: only Gemini takes a whole video
 'video':FLASH+['gemini-3.5-flash','gemini-3-flash-preview']+LITE+LATEST+BRAINS+OLD,
}
PAID_ONLY=re.compile(r'gemini-4-(carbon|argon|neon)|gemini-3\.1-pro|gemini-pro-latest|customtools',re.I)   # need a paid billing tier (owner's model list, Nov 2026)
MAX_TIERS=int(os.environ.get('GEMINI_MAX_TIERS','32'))
EXCLUDE=re.compile(r'embedding|tts|image|banana|imagen|veo|aqa|robotics|learnlm|gemma-[123]\b|gemma-[123]-|live|transcribe|audio|computer-use|native|thinking-exp|decision|lyria|genie|omni',re.I)
EVENTS=[]; _cool={}; _cache={'ids':None}
def key(): return os.environ.get('GEMINI_API_KEY','').strip()
def ev(m): EVENTS.append(time.strftime('%H:%M:%S ')+m); print('[router]',m,flush=True)
def discover(force=False):
    if _cache['ids'] is not None and not force: return _cache['ids']
    ids=[]
    if not key(): ev('no GEMINI_API_KEY secret: Gemini tiers disabled'); _cache['ids']=[]; return []
    tok=None
    try:
        while True:
            r=requests.get(BASE+'/models',headers={'x-goog-api-key':key()},params={'pageSize':100,**({'pageToken':tok} if tok else {})},timeout=30)
            if r.status_code!=200: ev(f'model discovery failed HTTP {r.status_code}'); break
            j=r.json()
            for m in j.get('models',[]):
                if 'generateContent' in m.get('supportedGenerationMethods',[]): ids.append(m['name'].split('/')[-1])
            tok=j.get('nextPageToken')
            if not tok: break
    except Exception as e: ev(f'model discovery error {type(e).__name__}')
    _cache['ids']=ids; return ids
def usable(m,ids,role):
    """A chain entry can be called: a Gemini id Google lists for this key, or a Groq/Kilo model whose key is set."""
    p=FP.split(m)[0]
    if p: return role!='video' and bool(FP.key(p))
    return m in ids and not EXCLUDE.search(m)
def rank(ids,role='vision'):
    chain=CHAINS.get(role,CHAINS['vision'])
    ok=[m for m in ids if (m.startswith('gemini-') or m.startswith('gemma-4')) and not EXCLUDE.search(m)]
    listed=[m for m in chain if usable(m,ids,role)]
    rest=[m for m in ok if m not in chain and not PAID_ONLY.search(m)]
    paid=[m for m in ok if m not in chain and PAID_ONLY.search(m)]
    def k(m):
        v=re.match(r'gemini-(\d+(?:\.\d+)?)',m); ver=float(v.group(1)) if v else 0.0
        tier=2 if 'flash-lite' in m else 0 if 'flash' in m else 1
        return (-ver,1 if re.search(r'preview|exp',m) else 0,tier,m)
    rest.sort(key=k); paid.sort(key=k)
    return (listed+rest+paid)[:MAX_TIERS]
class _Skip(Exception): pass
def _call(model,prompt,images,json_mode,timeout,extra_parts=()):
    provider,name=FP.split(model)
    if provider:
        try: r=FP.request(provider,name,prompt,images,timeout)
        except FP.TooBig as e: raise _Skip(f'{model}: {e}')
    else:
        parts=[{'text':prompt}]+list(extra_parts)
        for p in images or []: parts.append({'inline_data':{'mime_type':'image/jpeg','data':base64.b64encode(open(p,'rb').read()).decode()}})
        body={'contents':[{'parts':parts}]}
        if json_mode and not model.startswith('gemma-'): body['generationConfig']={'responseMimeType':'application/json'}
        r=requests.post(f'{BASE}/models/{model}:generateContent',headers={'x-goog-api-key':key()},json=body,timeout=timeout)
    if r.status_code==429:
        if re.search(r'limit:\s*0\b',r.text or ''):      # quota 0 = not in this key's tier (paid-only model): do not ask again this run
            _cool[model]=time.time()+6*3600; raise _Skip(f'{model}: not in your free tier (quota 0, 429)')
        try: ra=float(r.headers.get('Retry-After',60))
        except Exception: ra=60
        _cool[model]=time.time()+min(max(ra,20),900); raise _Skip(f'{model}: quota/rate limit (429)')
    if r.status_code==413: raise _Skip(f'{model}: request too large (413)')      # only this request: the model stays usable
    if r.status_code==402: _cool[model]=time.time()+6*3600; raise _Skip(f'{model}: no longer free (402)')
    if r.status_code in (400,404): _cool[model]=time.time()+3600; raise _Skip(f'{model}: HTTP {r.status_code}')
    if r.status_code in (401,403): _cool[model]=time.time()+3600; raise _Skip(f'{model}: auth/permission {r.status_code}')
    if r.status_code>=500: _cool[model]=time.time()+300; raise _Skip(f'{model}: server error {r.status_code}')
    txt=FP.text_of(r) if provider else r.json()['candidates'][0]['content']['parts'][0]['text']
    if json_mode: txt=json_text(txt)
    return txt
def json_text(txt):
    """The JSON in an answer: whole text, or without code fences, or the first {...} / [...] block (Gemma answers in plain text). Raises if none."""
    t=txt.strip(); t=re.sub(r'^```(?:json)?|```$','',t,flags=re.M).strip()
    try: json.loads(t); return t
    except ValueError: pass
    for a,b in (('{','}'),('[',']')):
        i,j=t.find(a),t.rfind(b)
        if 0<=i<j:
            try: json.loads(t[i:j+1]); return t[i:j+1]
            except ValueError: pass
    json.loads(t); return t
def wait_hint(role='vision'):
    """Seconds until the first tier of this role leaves its cooldown (0 = one is ready now, None = no tiers at all)."""
    tiers=rank(discover(),role)
    if not tiers: return None
    now=time.time(); return max(0.0,min(_cool.get(m,0)-now for m in tiers))
def ask(role,prompt,images=(),json_mode=False,timeout=120,extra_parts=()):
    ids=discover()
    if not ids and key(): ids=discover(True)      # a failed model listing is cached as empty: look once more before giving up
    tiers=rank(ids,role)
    if extra_parts: tiers=[m for m in tiers if not FP.split(m)[0]]     # an uploaded Gemini file only means something to Gemini
    if not tiers: return None,None
    for i,m in enumerate(tiers):
        if _cool.get(m,0)>time.time(): continue
        try:
            txt=_call(m,prompt,images,json_mode,min(timeout,75) if i<len(tiers)-1 else timeout,extra_parts)
            if i>0: ev(f'FALLBACK: primary {tiers[0]} unavailable, answered by tier {i+1} ({m})')
            return txt,m
        except _Skip as e: ev(str(e)+' -> next tier')
        except Exception as e:
            if 'Timeout' in type(e).__name__ or 'Connection' in type(e).__name__: _cool[m]=time.time()+900      # circuit breaker: an overloaded model is skipped for 15 min instead of costing 2 min per request
            ev(f'{m}: {type(e).__name__} {str(e)[:80]} -> next tier')
    ev('ALL model tiers failed for this request'); return None,None
# ---------- whole-video understanding (Gemini Files API) ----------
UPLOAD_BASE=os.environ.get('GEMINI_UPLOAD_BASE','https://generativelanguage.googleapis.com/upload/v1beta')
def upload_file(path,mime='video/mp4',timeout=900):
    """Resumable upload to the Files API, waits until the video is processed (ACTIVE). Returns the file resource dict."""
    size=os.path.getsize(path)
    h={'x-goog-api-key':key(),'X-Goog-Upload-Protocol':'resumable','X-Goog-Upload-Command':'start','X-Goog-Upload-Header-Content-Length':str(size),'X-Goog-Upload-Header-Content-Type':mime}
    r=requests.post(UPLOAD_BASE+'/files',headers=h,json={'file':{'display_name':os.path.basename(path)[:60]}},timeout=60)
    url=r.headers.get('X-Goog-Upload-URL')
    if not url: raise RuntimeError(f'file upload start refused HTTP {r.status_code}')
    with open(path,'rb') as f:
        r2=requests.post(url,headers={'x-goog-api-key':key(),'Content-Length':str(size),'X-Goog-Upload-Offset':'0','X-Goog-Upload-Command':'upload, finalize'},data=f,timeout=timeout)
    if r2.status_code!=200: raise RuntimeError(f'file upload failed HTTP {r2.status_code}')
    fj=r2.json()['file']
    for _ in range(int(os.environ.get('GEMINI_FILE_POLLS','72'))):
        st=requests.get(f"{BASE}/{fj['name']}",headers={'x-goog-api-key':key()},timeout=30).json()
        if st.get('state')=='ACTIVE': return st
        if st.get('state')=='FAILED': raise RuntimeError('Gemini could not process the video')
        time.sleep(float(os.environ.get('GEMINI_FILE_POLL_SLEEP','5')))
    raise RuntimeError('Gemini video processing timed out')
def delete_file(name):
    try: requests.delete(f'{BASE}/{name}',headers={'x-goog-api-key':key()},timeout=30)
    except Exception: pass
def ask_video(role,prompt,video_path,mime='video/mp4',json_mode=True,timeout=300):
    """Gemini WATCHES the whole video (frames + motion + audio). Returns (text, model) or (None, None). The uploaded copy is deleted afterwards."""
    if not discover(): return None,None
    try: fj=upload_file(video_path,mime)
    except Exception as e: ev(f'video upload failed: {type(e).__name__} {str(e)[:100]}'); return None,None
    try: return ask('video',prompt,json_mode=json_mode,timeout=timeout,extra_parts=[{'file_data':{'mime_type':fj.get('mimeType',mime),'file_uri':fj['uri']}}])
    finally: delete_file(fj['name'])
def report(roles=('identify','vision','json','reason')):
    """Writes analysis/model_report.json and returns text for the alert email: which models exist and the tier order per step."""
    ids=discover(); rep={'discovered':len(ids),'tiers':{r:rank(ids,r) for r in roles}}
    wanted=[m for m in dict.fromkeys(x for r in roles for x in CHAINS[r]) if not FP.split(m)[0] and m not in OLD]
    rep['unavailable_priority']=[m for m in wanted if m not in ids]
    rep['providers']={p:bool(FP.key(p)) for p in FP.BASES}
    try:
        os.makedirs('/home/claude/work/analysis',exist_ok=True); json.dump(rep,open('/home/claude/work/analysis/model_report.json','w'),indent=1)
    except Exception: pass
    lines=[f'Gemini models discovered: {len(ids)}; Groq key: {"yes" if rep["providers"]["groq"] else "no"}; Kilo key: {"yes" if rep["providers"]["kilo"] else "no"}']
    if not any(rep['tiers'].values()): lines.append('NO AI TIERS AVAILABLE (missing key, blocked, or quota): local fallback will be used and quality is degraded.')
    if rep['unavailable_priority']: lines.append('Requested but not found: '+', '.join(rep['unavailable_priority']))
    lines.append('Labelling tiers: '+' > '.join(rep['tiers']['vision']))
    return '\n'.join(lines)
if __name__=='__main__': print(report())
