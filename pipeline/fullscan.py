import subprocess, numpy as np, sys, json, os
from collections import deque
from PIL import Image
W,H=96,54; S=os.environ.get('LVG_SRC_DIR','/home/claude/work/src')
GRADUAL_K_S=0.4      # v4 (testing): length of the window the dissolve detector looks across (seconds)
def gradual_k(fps): return max(4,int(round(GRADUAL_K_S*fps)))
class Gradual:
    """v4 (testing): finds cross-dissolves and fades, which the frame-to-frame difference (full_<name>.npy) cannot see because
    the picture changes a little at every step. For the frame i it keeps a window of K+1 frames a=f[i-K], m=f[i-K/2], b=f[i]:
      dk  = mean |b - a|                 how different the two ends of the window are (large for a cut, a dissolve, a fast pan)
      res = mean |m - (a + b) / 2|       how far the middle frame is from the 50/50 mix of the two ends
    In a linear dissolve the middle frame IS the 50/50 mix, so res is near 0 while dk is large; in a hard cut res is about dk / 2,
    and in a pan or other real motion it is large too. pipeline/cutq.py turns (dk, res) into dissolve spans."""
    def __init__(self, K): self.K=K; self.ring=deque(maxlen=K+1)
    def push(self, f):
        self.ring.append(f)
        if len(self.ring)<self.K+1: return 0.0,0.0
        a,m,b=self.ring[0],self.ring[self.K//2],self.ring[-1]
        return float(np.abs(b-a).mean()), float(np.abs(m-(a+b)*0.5).mean())
def src_fps(name):
    try:
        r=subprocess.run(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=r_frame_rate','-of','json',f'{S}/{name}.mp4'],capture_output=True,text=True,timeout=60)
        n,d=json.loads(r.stdout)['streams'][0]['r_frame_rate'].split('/'); return float(n)/float(d or 1)
    except Exception: return 30.0
def dhash(f):
    im=Image.fromarray(f.reshape(H,W).astype(np.uint8)).resize((17,16),Image.BILINEAR); a=np.asarray(im,dtype=np.int16)
    return np.packbits((a[:,1:]>a[:,:-1]).flatten())      # 256 bits, used by scripts/dup_scan.py (same footage twice)
def scan(name):
    fps=src_fps(name); stride=max(1,int(round(fps/2.0))); K=gradual_k(fps); gr=Gradual(K)
    p=subprocess.Popen(['ffmpeg','-v','error','-i',f'{S}/{name}.mp4','-an','-vf',f'scale={W}:{H},format=gray','-f','rawvideo','-'],stdout=subprocess.PIPE)
    prev=None; d=[]; hs=[]; sd=[]; ts=[]; dk=[]; rs=[]
    while True:
        b=p.stdout.read(W*H)
        if len(b)<W*H: break
        f=np.frombuffer(b,np.uint8).astype(np.float32); d.append(0.0 if prev is None else float(np.abs(f-prev).mean())); prev=f
        x,y=gr.push(f); dk.append(x); rs.append(y)
        if (len(d)-1)%stride==0:
            try: hs.append(dhash(f)); sd.append(float(f.std())); ts.append((len(d)-1)/fps)
            except Exception: pass
    np.save(f'{S}/full_{name}.npy',np.array(d,dtype=np.float32)); print(name,len(d),flush=True)
    np.savez(f'{S}/gradual_{name}.npz',dk=np.array(dk,dtype=np.float32),res=np.array(rs,dtype=np.float32),k=np.int32(K))
    if hs: np.savez(f'{S}/hash_{name}.npz',h=np.array(hs,dtype=np.uint8),std=np.array(sd,dtype=np.float32),t=np.array(ts,dtype=np.float32))
if __name__=='__main__':
    for n in sys.argv[1:]: scan(n)
