"""Paints the picture the viewer will see in colour, and then never shows it.
Writes only (1) its complementary-colour twin to stare at and (2) a pure grey version. The colour is left to the retina."""
import sys, numpy as np
from PIL import Image, ImageFilter
B=sys.argv[1]; W,H=1920,1080; CO,RO=1360,771; N=1<<20
y,x=np.mgrid[0:H,0:W].astype(np.float32); x+=.5; y+=.5
rng=np.random.default_rng(3)
def noise(sx,sy,oct=5,seed=0):
    r=np.random.default_rng(seed); o=np.zeros((H,W),np.float32); a=.5
    for k in range(oct):
        g=(r.random((max(2,int(H/sy*2**k))+2,max(2,int(W/sx*2**k))+2))*255).astype(np.uint8)
        o+=a*np.asarray(Image.fromarray(g).resize((W,H),Image.BICUBIC),np.float32)/255; a*=.5
    return o
ss=lambda a,b,v:(lambda t:t*t*(3-2*t))(np.clip((v-a)/(b-a),0,1))
hz=690; cx,cy,R=960,540,205; d=np.hypot(x-cx,y-cy)
m=np.fromfile(B+'/mask.bin','<f4').reshape(-1,2); sc=205; bx,by=430,862
mx=(bx+(m[:,0])*sc).astype(int); my=(by-m[:,1]*sc).astype(int); fig=np.zeros((H,W),np.float32); ok=(mx>=0)&(mx<W)&(my>=0)&(my<H); np.add.at(fig,(my[ok],mx[ok]),1)
fig=Image.fromarray((np.clip(fig,0,1)*255).astype(np.uint8)).filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.0)); fig=np.clip(np.asarray(fig,np.float32)/255*1.5-.2,0,1)
hill=by+8-46*np.exp(-((x-520)/420)**2)+(x-520)*.055*(x>520)+38*(1-np.exp(-((x-520)/420)**2)); blade=np.abs(np.interp(x[0]*1.0,np.arange(W),rng.random(W)))*16; hillm=ss(0,2,y-(hill-blade[None,:]*.8)); 
cl=noise(900,120,5,5); cloud=ss(.50,.66,cl+.10*np.sin(y/70+x/900))*ss(hz-30,hz-260,y)*ss(R+10,R+130,d)
sky=ss(hz+1,hz-1,y); sun=ss(R+1.2,R-1.2,d)*sky; g=np.exp(-np.maximum(d-R,0)/260)
wv=noise(260,16,4,9); col=np.exp(-((x-cx)/(60+ (y-hz)*1.1))**2); glint=ss(.47,.60,wv+.16*col-.02)*col
# grey version (display values)
L=.50+.22*g+.10*(y/hz); L=L*(1-.20*cloud); L=np.where(sky>0.5,L,.0); L=L*(1-sun)+.96*sun; sea=.40+.16*(wv-.5)+.42*glint; L=L*sky+sea*(1-sky)
hl=.27+.22*(noise(14,60,3,12)-.45)-.06*ss(860,1080,y); L=L*(1-hillm)+hl*hillm; L=L*(1-fig)+.045*fig; L=np.clip(L,0,1)
# the twin: opposite hue, strong chroma
def C(*c): return np.array(c,np.float32)/255
t=np.clip(y/hz,0,1)[...,None]; A=C(0,196,214)*(1-t)+C(0,120,255)*t; A=A*(1-g[...,None]*.55)+C(20,64,255)*g[...,None]*.55; A=A*(1-.28*cloud[...,None])+C(0,205,170)*.28*cloud[...,None]
A=A*(1-sun[...,None])+C(62,20,255)*sun[...,None]; S=C(255,92,48)*(.92+.20*(wv[...,None]-.5)); gl=glint[...,None]; S=S*(1-gl*.9)+C(74,40,255)*gl*.9; A=A*sky[...,None]+S*(1-sky[...,None])
HL=C(232,34,210)*(.86+.5*(noise(14,60,3,12)[...,None]-.45)); A=A*(1-hillm[...,None])+HL*hillm[...,None]; A=A*(1-fig[...,None])+C(20,16,26)*fig[...,None]; A=np.clip(A,0,1)
lin=lambda v:np.where(v<=.04045,v/12.92,((v+.055)/1.055)**2.4)
j=np.arange(N)%(CO*RO); px=np.clip(((j%CO)+.5)*W/CO-.5,0,W-1); py=np.clip(((j//CO)+.5)*H/RO-.5,0,H-1)
def samp(a):
    x0=np.floor(px).astype(int); y0=np.floor(py).astype(int); x1=np.minimum(x0+1,W-1); y1=np.minimum(y0+1,H-1); u=(px-x0); v=(py-y0)
    if a.ndim==3: u=u[:,None]; v=v[:,None]
    return (a[y0,x0]*(1-u)+a[y0,x1]*u)*(1-v)+(a[y1,x0]*(1-u)+a[y1,x1]*u)*v
np.concatenate([samp(lin(A)),samp(lin(L))[:,None]],1).astype('<f4').tofile(B+'/canvas.bin')
if len(sys.argv)>2: # sanity check only: a crude opponent-process prediction of the after-image
    Y=(A@np.array([.299,.587,.114]))[...,None]; ch=A-Y; P=np.clip(L[...,None]-.42*ch*ss(0.03,.3,L)[...,None],0,1)
    Image.fromarray((np.hstack([A,np.repeat(L[...,None],3,2),P])*255).astype(np.uint8)).resize((1920,360)).save(sys.argv[2])
