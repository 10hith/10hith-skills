"""drift.py CLIP...: did the camera move? Matches small background patches between the first and last frame; prints zoom and shift (for 1920 px width)."""
import sys,subprocess,numpy as np
W,H,P,R=960,540,40,26
def fit(p,q):
    A=np.zeros((2*len(p),4)); A[0::2,0]=p[:,0]; A[0::2,1]=-p[:,1]; A[0::2,2]=1; A[1::2,0]=p[:,1]; A[1::2,1]=p[:,0]; A[1::2,3]=1
    return np.linalg.lstsq(A,q.ravel(),rcond=None)[0]
def use(m,p): return np.stack([m[0]*p[:,0]-m[1]*p[:,1]+m[2],m[1]*p[:,0]+m[0]*p[:,1]+m[3]],1)
for f in sys.argv[1:]:
    v=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i',f,'-vf',f'scale={W}:{H}','-pix_fmt','gray','-f','rawvideo','-'],capture_output=True).stdout,np.uint8).reshape(-1,H,W).astype(float)
    a,b=v[0],v[-1]; p=[];q=[]
    for y in range(R,H-P-R,36):
        for x in range(R,W-P-R,36):
            t=a[y:y+P,x:x+P]; t=t-t.mean(); s=np.sqrt((t*t).sum())
            if s/P<2: continue
            w=np.lib.stride_tricks.sliding_window_view(b[y-R:y+P+R,x-R:x+P+R],(P,P)); w0=w-w.mean((2,3),keepdims=True)
            c=(w0*t).sum((2,3))/(s*np.sqrt((w0*w0).sum((2,3)))+1e-6); j=np.unravel_index(c.argmax(),c.shape)
            if c[j]>.8: p.append((x+P/2-W/2,y+P/2-H/2)); q.append((x+P/2-W/2+j[1]-R,y+P/2-H/2+j[0]-R))
    p,q=np.array(p,float),np.array(q,float); g=np.random.default_rng(0); best=None
    for _ in range(600):
        i=g.choice(len(p),2,replace=False)
        if np.hypot(*(p[i[0]]-p[i[1]]))<80: continue
        k=np.hypot(*(use(fit(p[i],q[i]),p)-q).T)<1.6
        if best is None or k.sum()>best.sum(): best=k
    m=fit(p[best],q[best]); print(f.split('/')[-1],len(v),'frames  zoom %.3f  shift %.0f,%.0f px  patches %d/%d'%(np.hypot(m[0],m[1]),2*m[2],2*m[3],best.sum(),len(p)))
