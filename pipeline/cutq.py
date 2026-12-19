import numpy as np, sys, json, os
S=os.environ.get('LVG_SRC_DIR','/home/claude/work/src')
def cuts(name,a,b,fps,thr=14.0,k=3.0):
    d=np.load(f'{S}/full_{name}.npy'); out=[]
    for i in range(max(int(a*fps),9),min(int(b*fps),len(d)-9)):
        loc=np.median(np.concatenate([d[i-8:i],d[i+1:i+9]]))
        if d[i]>max(thr,k*loc+6): out.append((round((i+1)/fps,2),round(float(d[i]),1)))
    m=[]
    for t,v in out:
        if m and t-m[-1][0]<0.1:
            if v>m[-1][1]: m[-1]=(t,v)
        else: m.append((t,v))
    return m
# ---- v4 (testing): cross-dissolves and fades -------------------------------------------------------------------------------
# cuts() sees only hard cuts (one big jump between two frames). A dissolve changes the picture a little at every frame, so it never
# reaches the threshold and a clip could contain the blend of two shots (ghost frames). fullscan.py writes, for every frame, dk (how
# different the frame K steps back is) and res (how far the middle frame is from the 50/50 mix of both ends); in a linear dissolve res is
# near 0 while dk is large (see fullscan.Gradual). A frame is a dissolve candidate when dk > DK_MIN and res <= max(RES_FLOOR, RES_FRAC * dk).
DK_MIN=14.0; RES_FRAC=0.3; RES_FLOOR=2.5; PAD_S=0.1
def find_dissolves(dk,res,K,fps,a=0.0,b=None,dk_min=DK_MIN,res_frac=RES_FRAC,res_floor=RES_FLOOR,pad=PAD_S):
    """[(start_s, end_s)] of dissolve / fade zones in [a, b] seconds, padded by `pad` on both sides."""
    n=len(dk); lo=max(K,int(a*fps)); hi=n if b is None else min(n,int(b*fps)+1)
    cand=[i for i in range(lo,hi) if dk[i]>dk_min and res[i]<=max(res_floor,res_frac*dk[i])]
    spans=[]
    for i in cand:
        if spans and i-spans[-1][1]<=2: spans[-1][1]=i
        else: spans.append([i,i])
    return [(round(max(0.0,(f-K)/fps-pad),2),round(l/fps+pad,2)) for f,l in spans]
def dissolves(name,a,b,fps):
    """Dissolve zones of a scanned source, or [] when the scan has no gradual data (older scans)."""
    p=f'{S}/gradual_{name}.npz'
    if not os.path.exists(p): return []
    try:
        g=np.load(p); return find_dissolves(g['dk'],g['res'],int(g['k']),fps,a,b)
    except Exception: return []
if __name__=='__main__':   # python3 cutq.py name a b fps
    print(cuts(sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4])), dissolves(sys.argv[1],float(sys.argv[2]),float(sys.argv[3]),float(sys.argv[4])))
