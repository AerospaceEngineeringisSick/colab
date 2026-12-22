"""Checks what the film says about itself. python3 check.py BUILD FILM.mp4"""
import sys, subprocess, re, os, numpy as np
B,F=sys.argv[1:3]; here=os.path.dirname(os.path.abspath(__file__)); ok=True
T={k:float(v) for k,v in re.findall(r'#define T_(\w+) ([\d.]+)',open(here+'/src/shots.h').read())}
def say(p,m): global ok; ok&=bool(p); print('PASS' if p else 'FAIL',m)
def yuv(t,n=1):
    r=subprocess.run(['ffmpeg','-v','error','-ss',str(t),'-i',F,'-frames:v',str(n),'-pix_fmt','yuv420p','-f','rawvideo','-'],capture_output=True,check=True).stdout
    a=np.frombuffer(r,np.uint8).reshape(-1,1080*3//2,1920).astype(int); return a[:,:1080],a[:,1080:1350].reshape(-1,540,960),a[:,1350:].reshape(-1,540,960)
# "One million points of light. None added. None removed."
N=1<<20; src=open(here+'/src/core.h').read(); say('N = 1 << 20' in src and N==1048576,'one array of 1,048,576 points')
for f,w in (('prompt.bin',4),('end.bin',2),('scripts.bin',4),('canvas.bin',4)): say(os.path.getsize(f'{B}/{f}')==N*w*4,f'{f}: a target for every point, no more')
# "Same box. Same gold." Rigid pieces, one destination each, landing exactly on a^2 + b^2
r=np.random.default_rng(0); p=r.random((400000,2))*7; x,y=p.T; tri=lambda u,v:u/3+v/4<1
g=p[~(tri(x,y)|tri(7-x,7-y)|tri(y,7-x)|tri(7-y,x))]; hits=np.zeros(len(g),int); inA=np.zeros(len(g),bool)
for i in range(-3,4):
    for j in range(-3,4):
        u=g[:,0]-3+4*i-3*j; v=g[:,1]+3*i+4*j; b=(u>=0)&(u<4)&(v>=0)&(v<4); a=(u>=4)&(u<7)&(v>=0)&(v<3); hits+=a|b; inA|=a
say((hits==1).all(),f'every gold point has exactly one destination ({len(g):,} tried)'); say(abs(inA.mean()-9/25)<.004,f'share landing in a^2 is {inA.mean():.4f} (9/25 = 0.36)')
# "There is no colour on this screen."
d=0
for t in np.arange(T['GREY']+.1,T['COLLAPSE']-.1,.9): _,u,v=yuv(t); d=max(d,abs(u-128).max(),abs(v-128).max())
say(d<=1,f'grey section, decoded from the finished file: largest chroma deviation {d}/128')
# the picture you stare at is still, and the change is a single cut
a,b=yuv(T['GREY']-14)[0][0],yuv(T['GREY']-5)[0][0]; m=np.ones((1080,1920),bool); m[500:660,540:1380]=False; say(abs(a-b)[m].mean()<1.0,f'stare picture holds still away from the dot: mean change {abs(a-b)[m].mean():.3f}/255 over 9 s')
# every line stays readable: .75 s to assemble, then .5 s plus .4 s a word (150 words a minute) fully formed
C=[l.rstrip('\n').split('|') for l in open(here+'/src/captions.txt',encoding='utf8') if l[0]!='#' and l.strip()]
slow=min((float(c[2])-float(c[1])-.75-.5-.4*len(c[-1].replace('\\n',' ').split()),c[-1]) for c in C if c[0] not in('dot','three','two','one')); say(slow[0]>-.02,f'every caption can be read; tightest has {slow[0]:.2f} s spare: {slow[1]}')
# "I never sent you one." Warm light over the sky before or after would make that a lie
y0,u0,v0=yuv(T['GREY']-12); say(u0[0][:300].mean()>150 and v0[0][:300].mean()<110,f'sky you stare at is blue (Cb {u0[0][:300].mean():.0f}, Cr {v0[0][:300].mean():.0f})')
# README: no strobing. After WCAG 2.3.1 general flash: no region a quarter the size of a 10-degree view may make more than 3 light/dark pairs of 10% in any second.
# Brightness is averaged over each region first, so things moving through it don't count but the region pulsing does. Not a certified photosensitivity test
r=subprocess.run(['ffmpeg','-v','error','-i',F,'-vf','scale=160:90:flags=area','-pix_fmt','gray','-f','rawvideo','-'],capture_output=True,check=True).stdout
L=np.clip((np.frombuffer(r,np.uint8).reshape(-1,90,160).astype(np.float32)-16)/219,0,1)**2.2; worst=(0,0)
for h,w in ((15,26),(20,20),(30,13),(10,40)):
    c=np.pad(L.cumsum(1).cumsum(2),((0,0),(1,0),(1,0))); R=((c[:,h:,w:]-c[:,:-h,w:]-c[:,h:,:-w]+c[:,:-h,:-w])/(h*w))[:,::3,::3]; lo=hi=R[0]; way=np.zeros(R[0].shape,int); sw=np.zeros(R.shape,np.int32)
    for i,l in enumerate(R):
        up=(way<=0)&(l-lo>=.1)&(lo<.8); dn=(way>=0)&(hi-l>=.1)&(l<.8); sw[i]=up|dn; way=np.where(up,1,np.where(dn,-1,way))
        lo=np.where(up|dn,l,np.minimum(lo,l)); hi=np.where(up|dn,l,np.maximum(hi,l))
    c=np.pad(sw.cumsum(0),((1,0),(0,0),(0,0))); n=(c[30:]-c[:-30]).max((1,2)); worst=max(worst,(n.max(),n.argmax()/30))
say(worst[0]<=6,f'flashing: no region swings more than {worst[0]} times in a second (at {worst[1]:.0f} s); limit 6')
pr=subprocess.run(['ffprobe','-v','error','-show_entries','stream=codec_name,width,height,nb_frames,duration','-of','csv=p=0',F],capture_output=True,text=True).stdout.split(); print('    ',pr); print('     size %.1f MB'%(os.path.getsize(F)/1e6)); n=str(round(T['END']*30)); say(n in pr[0],n+' frames'); sys.exit(not ok)
