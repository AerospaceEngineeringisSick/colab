"""The score. Six pitches (D E F# A B C#, any octave) carry every melody in the film; only the order changes.
Piano/strings/choir: FluidSynth playing MuseScore_General. Everything else is synthesised here from sines and noise."""
import re, sys, os, struct, subprocess, numpy as np
from scipy import signal
from scipy.io import wavfile
B=sys.argv[1]; SR=48000; HERE=os.path.dirname(os.path.abspath(__file__))
T={m[0]:float(m[1]) for m in re.findall(r'#define T_(\w+) ([\d.]+)',open(HERE+'/shots.h').read())}
CAP=[l.rstrip('\n').split('|') for l in open(HERE+'/captions.txt',encoding='utf8') if l[0]!='#' and l.strip()]
C={c[0]:(float(c[1]),float(c[2])) for c in CAP}
END=T['END']; NS=int(END*SR); beat=.8; bar=3.2; rng=np.random.default_rng(11)
def P(n): # 'F#4' -> midi
    m=re.match(r'([A-G])(#|b)?(-?\d)',n); return {'C':0,'D':2,'E':4,'F':5,'G':7,'A':9,'B':11}[m[1]]+{'#':1,'b':-1,None:0}[m[2]]+12*(int(m[3])+1)
# ---------------------------------------------------------------- midi stems
stems={}
def note(st,t,n,d,v):
    if isinstance(n,str): n=P(n)
    if t<END and v>0: stems.setdefault(st,[]).append((t,n,d,int(min(127,max(1,v)))))
def chord(st,t,ns,d,v,spread=0):
    for i,n in enumerate(ns.split() if isinstance(ns,str) else ns): note(st,t+i*spread,n,d,v)
def render(st,prog,bank=0,gain=.6):
    ev=[]
    for t,n,d,v in stems[st]: ev+= [(t,1,n,v),(t+d,0,n,0)]
    ev.sort(key=lambda e:(e[0],e[1])); TPS=960
    def vl(x):
        o=[x&127]; x>>=7
        while x: o.append((x&127)|128); x>>=7
        return bytes(o[::-1])
    b=vl(0)+bytes([0xFF,0x51,3])+(1000000).to_bytes(3,'big')+vl(0)+bytes([0xB0,0,bank])+vl(0)+bytes([0xC0,prog]); last=0
    for t,on,n,v in ev:
        k=int(round(t*TPS)); b+=vl(k-last)+bytes([0x90 if on else 0x80,n,v]); last=k
    b+=vl(TPS*4)+bytes([0xFF,0x2F,0]); mid=f'{B}/{st}.mid'; open(mid,'wb').write(b'MThd'+struct.pack('>IHHH',6,0,1,TPS)+b'MTrk'+struct.pack('>I',len(b))+b)
    subprocess.run(['fluidsynth','-ni','-q','-r',str(SR),'-g',str(gain),'-R','0','-C','0','-T','wav','-O','float','-F',f'{B}/{st}.wav','/usr/share/sounds/sf3/MuseScore_General.sf3',mid],check=True,capture_output=True)
    a=__import__('soundfile').read(f'{B}/{st}.wav')[0].astype(np.float32); a=a/(32768. if a.dtype.kind=='i' else 1); o=np.zeros((NS,2),np.float32); n=min(NS,len(a)); o[:n]=a[:n]; return o
hum=lambda s=.012: rng.normal(0,s)
# --- act 1: the drop gives the motif; it grows into an ostinato
M=['D5','A4','F#5','E5']                                  # the cell
im=T['IMPACT']
for k,n in enumerate(['D6','A5','F#6','E6']): note('cel',im+1.6+k*.8,n,3,46-3*k)
prog=[('B1','B2 F#3 A3 D4'),('G1','G2 D3 B3 F#4'),('D2','D3 A3 E4 F#4'),('A1','A2 E3 B3 D4')]  # Bm7 Gmaj7 Dadd9 Asus
t=T['GALAXY']; b=0
while t<T['PROOF']-.1:
    bass,ch=prog[(b//1)%4]; inten=min(1,(t-T['GALAXY'])/28); chord('str',t,ch,bar*1.04,34+48*inten); note('bass',t,bass,bar,56+42*inten)
    if inten>.55: chord('str',t,[P(x)+12 for x in ch.split()[1:]],bar*1.04,24+46*inten)
    pat=[M[0],M[1],M[2],M[1],M[3],M[1],M[2],M[1]] if b%2==0 else [M[2],M[1],M[3],M[0],M[1],M[3],M[1],M[0]]
    for k in range(8):
        tt=t+k*.4
        if tt<T['PROOF']-.1: note('pno',tt+hum(.006),pat[k],1.2,30+44*inten+(8 if k%4==0 else 0))
        if inten>.5 and tt<T['PROOF']-.1: note('pno',tt+.2+hum(.006),P(pat[(k+3)%8])+12,.6,18+36*inten)
    if T['WHALE']-.1<t<T['ROCKET']: note('hrn',t,['F#4','E4','D4','B3'][b%4],bar,58)
    if t>=T['IGNITE']-.1:
        note('hrn',t,['D4','F#4','A4','E4'][b%4],bar*.98,84); note('hrn',t+1.6,['A4','B4','F#4','A4'][b%4],1.55,82); chord('chr',t,[P(x)+12 for x in ch.split()[1:3]],bar,40+34*inten)
        for k in range(4): note('bass',t+k*.8,bass,.5,78+10*(k==0))
    t+=bar; b+=1
# --- act 2: the proof. clean, dry, inevitable
t=T['PROOF']; seq=['D4','F#4','A4','D5','E5','D5','A4','F#4']; k=0
chords=[('D2','D3 A3 F#4'),('B1','B2 F#3 D4'),('G1','G2 D3 B3'),('A1','A2 E3 C#4')]
while t<T['MIND']-.1:
    i=int((t-T['PROOF'])/bar+1e-6); bs,ch=chords[i%4]; note('pno',t+hum(.004),P(seq[k%8])+(12 if T['SLIDE']<=t<T['SLIDE']+4.8 else 0),.5,44 if k%2 else 52)
    if k%8==0: note('bass',t,bs,bar,48); chord('str',t,ch,bar,30)
    t+=.4; k+=1
for q,n in zip((0,.8,1.6),('A5','B5','D6')): note('cel',C['pyth'][0]+q,n,3,58)
chord('str',C['pyth'][0],'D3 A3 D4 F#4 A4',3.3,60); chord('str',C['true'][0],'G2 D3 B3 E4',5.0,46); chord('str',C['looks'][0],'A2 E3 A3 D4',2.6,42); chord('str',C['looks'][0]+1.6,'A2 E3 A3 C#4',1.6,40)
# --- act 2b: mind, eye. Harmony opens a hole
t0=T['MIND']+1.6; chord('str',t0,'B2 F#3 C#4',6.2,36); chord('chr',t0,'F#4 C#5',6.0,34)
for k in range(15): note('cel',t0+k*.4+hum(.05),['B5','C#6','F#6','E6','A5','D6'][rng.integers(6)],1.5,int(24+16*rng.random()))
chord('str',T['LOOK'],'G2 D3 F#3 B3',6.6,50); chord('chr',T['LOOK'],'B4 D5 F#5',6.0,44); note('bass',T['LOOK'],'G1',6.4,64)
for q,n in ((0,'F#5'),(1.6,'E5'),(3.2,'D5'),(4.8,'B4')): note('pno',C['never'][0]+q-.5,n,3,44)
chord('str',C['believed'][0],'E3 B3 D4 F#4',7.2,46); note('bass',C['believed'][0],'E1',7.0,58); chord('chr',C['believed'][0]+1,'B4 E5',5.4,36)
# --- act 3: the walk. the cell again, slower, as a song
w=T['WALK']+1.2; song=[ # (beat, note, len, vel)
 (0,'D5',2,50),(2,'A4',1,42),(3,'F#5',2,54),(5,'E5',3,48), (8,'D5',2,50),(10,'B4',1,42),(11,'E5',2,52),(13,'D5',3,46),
 (16,'F#5',2,56),(18,'E5',1,48),(19,'A5',2,60),(21,'F#5',3,52), (24,'E5',2,52),(26,'D5',1,44),(27,'B4',2,48),(29,'A4',3,44)]
har=[('D2','D3 A3 F#4'),('D2','F#3 A3 D4'),('G1','G2 D3 B3'),('G1','G2 E3 B3'),('B1','B2 F#3 D4'),('B1','B2 A3 D4'),('G1','G2 D3 B3'),('A1','A2 E3 B3')]
def arp(t,bs,ch,v,n=4,st='pno'):
    note(st,t+hum(),bs,3.4,v+4); c=ch.split(); sq=[c[0],c[1],c[2],c[1]]
    for k in range(n): note(st,t+.4+k*.8*(4/n)*.99+hum(),sq[k%4],2.2,v-6+rng.integers(-3,4))
rep=0
for r in range(2):
    base=w+r*32*beat*1.0
    for (bt,n,l,v) in song:
        t=base+bt*beat
        if t<T['LETGO']-.6: note('pno',t+hum(),P(n),l*beat*1.15,v+4*r); 
        if r==1 and t<T['LETGO']-.6: note('pno',t+hum(),P(n)+12,l*beat,v-12)
    for i,(bs,ch) in enumerate(har):
        t=base+i*4*beat*1.0
        if t<T['LETGO']-1.0:
            arp(t,bs,ch,34+3*r,4)
            if t>w+12: chord('str',t,ch,bar*1.05,26+14*min(1,(t-w)/26)); note('bass',t,bs,bar,34+10*r)
# letting go: everything stops but one string and one held note
note('pno',T['LETGO'],'B4',5,40); note('pno',T['LETGO']+1.6,'A4',5,34); note('pno',T['LETGO']+3.4,'F#4',7,30); chord('vln',T['LETGO']+2.0,'F#5',7.2,34); chord('vln',T['LETGO']+5.0,'B3 D4',4.4,28)
# everything you told me
t=C['told'][0]; 
for i,(bs,ch) in enumerate([('G1','G2 D3 B3'),('A1','A2 E3 C#4'),('B1','B2 F#3 D4'),('G1','G2 D3 B3 F#4'),('D2','D3 A3 F#4 D5'),('A1','A2 E3 A3 E4'),('G1','G2 D3 B3 F#4')]):
    v=34+7*i if i<5 else 60-6*(i-5)
    arp(t,bs,' '.join(ch.split()[:3]),32+4*min(i,4)); chord('str',t,ch,bar*1.05,v); note('bass',t,bs,bar,30+5*i)
    if i>=2: chord('chr',t,[P(x)+12 for x in ch.split()[1:3]],bar,30+5*i)
    t+=bar
for bt,n,l,v in [(0,'B4',2,44),(2,'D5',2,46),(4,'E5',3,50),(7,'C#5',1,44),(8,'D5',2,50),(10,'F#5',2,56),(12,'A5',3,64),(15,'B5',1,66),(16,'A5',3,72),(19,'F#5',2,64),(21,'E5',3,58),(24,'D5',4,52)]:
    note('pno',C['told'][0]+bt*beat+hum(),n,l*beat*1.2,v); 
    if bt>=12: note('vln',C['told'][0]+bt*beat,n,l*beat,v-14)
# --- the stare: strings gather under a held D
sb=(T['GREY']-C['look'][0])/8
for i,(ch,v) in enumerate([('D3 A3',26),('D3 A3',30),('D3 A3 D4',34),('D3 A3 E4',38),('G2 D3 B3 D4',44),('G2 D3 B3 F#4',50),('A2 E3 A3 D4',58),('A2 E3 A3 E4 A4',68)]): chord('str',C['look'][0]+i*sb,ch,sb+.1,v); (i>4 and chord('chr',C['look'][0]+i*sb,[P(x)+12 for x in ch.split()[1:3]],sb,v-14))
# --- the reveal: the whole choir
g=T['GREY']; chord('chr',g,'D3 A3 D4 F#4 A4 D5 F#5',8.4,92); chord('str',g,'D3 A3 D4 F#4 A4 D5',8.4,84); note('bass',g,'D1',8,96); note('bass',g,'D2',8,88)
for k,n in enumerate(['D6','A5','F#6','E6','A6','F#6','D6','A5']): note('cel',g+.05+k*.4,n,3,62-4*k)
chord('str',g+8.0,'G2 D3 B3 F#4',8.6,48); chord('chr',g+8.0,'B4 D5',8.2,40); note('bass',g+8,'G1',8.4,52)
for q,n in ((0,'D5'),(.8,'A4'),(1.6,'F#5'),(2.4,'E5'),(4.0,'D5')): note('pno',C['sent'][0]+q,n,3.2,48)
# --- the dot
for q,n in ((0,'D5'),(1.6,'E5')): note('pno',C['agi'][0]+q*.8,n,2.5,40)
note('pno',C['idk'][0],'F#5',3,36); note('pno',C['idk'][0]+.8,'E5',4,32)
chord('pno',T['CARD']+.4,'D3 A3 F#4 A4 D5',7,40,.09); note('pno',T['CARD']+2.2,'E5',5,34); note('bass',T['CARD']+.4,'D2',6,34); chord('str',T['CARD']+.4,'D3 A3 F#4',5.5,28)
# ---------------------------------------------------------------- render stems in parallel
from concurrent.futures import ThreadPoolExecutor
PG={'pno':(0,0,.75),'cel':(8,0,.7),'str':(48,0,.7),'bass':(43,0,.75),'hrn':(60,0,.6),'chr':(52,0,.7),'vln':(40,0,.55)}
with ThreadPoolExecutor(4) as ex: S=dict(zip(PG,ex.map(lambda k:render(k,*PG[k]),PG)))
f=lambda b,a,x:signal.lfilter(b,a,x,axis=0).astype(np.float32)
lp=lambda x,c,o=2:f(*signal.butter(o,c/(SR/2)),x); hp=lambda x,c,o=2:f(*signal.butter(o,c/(SR/2),'high'),x)
S['pno']=lp(S['pno'],5200,1)*1.35                    # felt
# ---------------------------------------------------------------- synthesised layers
fx=np.zeros((NS,2),np.float32); dry=np.zeros((NS,2),np.float32)
def add(buf,t,x,g=1,pan=0):
    i=int(t*SR); 
    if i<0: x=x[-i:]; i=0
    n=min(len(x),NS-i)
    if n<=0: return
    if x.ndim==1: x=np.stack([x*np.cos((pan+1)*np.pi/4),x*np.sin((pan+1)*np.pi/4)],1)*1.2
    buf[i:i+n]+=(x[:n]*g).astype(np.float32)
tt=lambda d:np.arange(int(d*SR))/SR
def env(d,a,r): t=tt(d); return np.clip(t/a,0,1)*np.clip((d-t)/r,0,1)
def nz(d,seed=0): return np.random.default_rng(seed).standard_normal(int(d*SR)).astype(np.float32)
def sweep(d,f0,f1,seed,q=1.2): # filtered-noise whoosh: crossfade of bands
    n=nz(d,seed); t=tt(d)/d; out=np.zeros_like(n); K=7
    for k in range(K):
        fc=f0*(f1/f0)**(k/(K-1)); b,a=signal.butter(2,[fc/1.35/(SR/2),min(.95,fc*1.35/(SR/2))],'band'); out+=signal.lfilter(b,a,n)*np.exp(-((t-k/(K-1))*K/1.3)**2)
    return out
def whoosh(t,d,g,f0=200,f1=2600,seed=0): 
    e=np.sin(np.pi*tt(d)/d)**2; a=sweep(d,f0,f1,seed)*e; b=sweep(d,f0,f1,seed+99)*e; add(fx,t,np.stack([a,b],1),g)
def boom(t,g,f0=78,f1=31,d=4.5): x=tt(d); ph=2*np.pi*np.cumsum(f1+(f0-f1)*np.exp(-x*7))/SR; s=np.sin(ph)*np.exp(-x*1.15)+.35*np.sin(2*ph)*np.exp(-x*3); add(dry,t,np.tanh(s*1.6),g); add(fx,t,lp(nz(.5,5),260)*np.exp(-tt(.5)*12),g*1.6)
# typing
sys.path.insert(0,HERE); k0=0
for ms in range(1100,6200,4):
    t=ms/1000; x=min(1,max(0,(t-1.1)/5)); k=int(x*106.5+1.3*np.sin(x*41)*np.sin(x*np.pi))
    if k>k0:
        k0=k; r=np.random.default_rng(k); x=tt(.045); s=hp(nz(.045,k),1800)*np.exp(-x*170)*.5+np.sin(2*np.pi*(1500+400*r.random())*x)*np.exp(-x*240)*.25+np.sin(2*np.pi*190*x)*np.exp(-x*110)*.35; add(fx,t,s,.11*(.7+.5*r.random()),r.random()*.5-.25)
x=tt(6.6); add(dry,0,np.sin(2*np.pi*55*x)*env(6.6,2,3),.020)
x=tt(1.6); add(fx,7.0,(np.sin(2*np.pi*1174.7*x)+.4*np.sin(2*np.pi*2349*x))*np.exp(-x*3),.05)      # 'draw' lights up
whoosh(im-3.4,2.0,.10,300,1500,3); x=tt(.62); add(fx,im-.95,np.sin(2*np.pi*np.cumsum(1500*np.exp(-x*1.6))/SR)*env(.62,.05,.2),.035)
# impact: water
x=tt(1.1); sl=lp(hp(nz(1.1,71),170),1500)*np.exp(-x*7.5); add(fx,im,np.stack([sl,np.roll(sl,400)],1),.62); x=tt(3); add(fx,im,(np.sin(2*np.pi*146.8*x)+.7*np.sin(2*np.pi*220*x)+.4*np.sin(2*np.pi*369.99*x))*np.exp(-x*1.5),.16)
boom(im,.85); x=tt(.5); add(fx,im,np.sin(2*np.pi*np.cumsum(300+900*x/.5)/SR)*np.exp(-x*13),.30); add(fx,im+.02,hp(nz(2.4,8),900)*np.exp(-tt(2.4)*3.4),.10); add(fx,im+.86,np.sin(2*np.pi*np.cumsum(420+1500*x)/SR)*np.exp(-x*15),.12)
r=np.random.default_rng(5)
for q in range(46):
    x=tt(.16); f0=700+2300*r.random(); add(fx,im+.35+1.9*r.random()**1.5,np.sin(2*np.pi*np.cumsum(f0*(1+1.2*x/.16))/SR)*np.exp(-x*38),.030*r.random(),r.random()*1.6-.8)
# rearrangements
for t0,d,g,a,b in ((T['GALAXY']-.2,3.2,.11,160,1800),(T['WHALE']-.6,2.8,.12,1500,220),(T['ROCKET']-.6,2.4,.12,200,2400),(T['DNA']-.55,1.2,.15,400,3600),(T['TREE']-.55,1.2,.15,400,3000),(T['WINGS']-.55,1.2,.15,500,4200),(T['SCRIPTS']-.3,2.6,.12,250,2600),(T['PROOF']-.4,2.8,.14,2600,240),(T['MIND']-.1,3.0,.10,240,2200),(T['EYE']-.1,3.0,.10,2000,260),(T['CANVAS']-.1,3.4,.09,180,1400),(T['COLLAPSE'],3.0,.11,2600,180),(T['CARD'],1.8,.05,400,1800)): whoosh(t0,d,g,a,b,int(t0))
# whale
def call(t,d,fs,g,pan):
    x=tt(d); f_=np.interp(x/d,np.linspace(0,1,len(fs)),fs)*(1+.012*np.sin(2*np.pi*5.3*x)); ph=2*np.pi*np.cumsum(f_)/SR; add(fx,t,(np.sin(ph)+.45*np.sin(2*ph)+.22*np.sin(3*ph)+.1*np.sin(5*ph))*env(d,.35,.7),g,pan)
call(T['WHALE']+2.0,2.5,[147,165,220,294,277],.10,-.3); call(T['WHALE']+5.0,2.6,[220,185,165,147,110],.09,.3); add(fx,T['WHALE'],lp(nz(8.4,21),240)*env(8.4,2,2),.10)
# ignition
ig=T['IGNITE']; d=6.9; x=tt(d); br=np.cumsum(nz(d,31)); br=hp(br,24); br/=np.abs(br).max(); cr=nz(d,32)*(np.abs(lp(nz(d,33),22))**1.5*60); e=np.clip((x+.1)/.35,0,1)*np.clip((d-x)/1.3,0,1); add(dry,ig-.1,np.stack([br,np.roll(br,900)],1)*e[:,None],.62); add(fx,ig-.1,hp(lp(cr,2600),130)*e,.055); boom(ig,.6,60,27)
# proof: each triangle lands
for q in (2.45,3.45,4.2): x=tt(.5); add(fx,T['SLIDE']+q,(np.sin(2*np.pi*146.8*x)*np.exp(-x*14)+.4*np.sin(2*np.pi*587.3*x)*np.exp(-x*22)+.15*nz(.5,9)*np.exp(-x*90)),.22)
for q in (.2,1.0,1.8): whoosh(T['SLIDE']+q,1.7,.035,500,1500,int(q*10))
# mind: static sparks
r=np.random.default_rng(77)
for q in range(150): x=tt(.05); add(fx,T['MIND']+1.8+6.6*r.random(),np.sin(2*np.pi*(1800+4200*r.random())*x)*np.exp(-x*110),.016*r.random(),r.random()*1.8-.9)
# hearts
def heart(t,g): 
    for o,a in ((0,1),(.26,.7)): x=tt(.32); add(dry,t+o,np.sin(2*np.pi*np.cumsum(44+38*np.exp(-x*30))/SR)*np.exp(-x*13)*np.clip(x/.006,0,1),g*a)
t=T['LOOK']+.4
while t<T['DIVE']+3.0: heart(t,.34+.10*max(0,(t-T['DIVE']+3)/6)); t+=.96
x=tt(3.6); add(dry,T['DIVE'],np.sin(2*np.pi*np.cumsum(38+46*(x/3.6)**2)/SR)*(x/3.6)**2*np.clip((3.6-x)/.12,0,1),.42); whoosh(T['DIVE']-.2,3.8,.16,140,1800,41)
# walk: wind, steps, snow
d=T['CANVAS']-T['WALK']+4; n=nz(d,51); g1=.5+.5*lp(nz(d,52),.25,1)/.004; g1=np.clip(g1,.15,1.6); wd=np.stack([lp(hp(n,160),620),lp(hp(np.roll(n,7000),160),620)],1)*(g1*env(d,3,4))[:,None]; add(fx,T['WALK']-1,wd,.055)
def speed(t):
    ss=lambda a,b,v:(lambda q:q*q*(3-2*q))(np.clip((v-a)/(b-a),0,1)); mx=lambda a,b,q:a+(b-a)*q; L=T['LETGO']-T['WALK']; R=T['REBORN']-T['WALK']
    v=mx(1.18,.92,ss(15,21,t)); v=mx(v,.42,ss(20,28,t)); v=mx(v,0,ss(28.6,30.6,t)); v=mx(v,.40,ss(L+7.2,L+9,t)); v=mx(v,.95,ss(R+2.5,R+4.5,t)); return mx(v,0,ss(53.6,55.6,t))
g2=np.arange(-6,60,.005); X=np.concatenate([[0],np.cumsum(speed(g2)*.005)])[:-1]; L=T['LETGO']-T['WALK']; R=T['REBORN']-T['WALK']
def steps(lo,hi,strf,off,gain,pan,seed):
    ph=X/np.vectorize(strf)(g2)*2+off; idx=np.where(np.floor(ph[1:])>np.floor(ph[:-1]))[0]
    for q,i in enumerate(idx):
        t=g2[i]
        if lo<t<hi and speed(t)>.08: x=tt(.16); snow=np.clip((t-22)/4,0,1); s=lp(hp(nz(.16,seed+q),260+500*snow),1500+2400*snow)*np.exp(-x*(34-12*snow))*np.clip(x/.012,0,1); add(fx,T['WALK']+t,s,gain*(.8+.4*np.random.default_rng(q).random()),pan)
st=lambda t:np.clip((t-16)/13,0,1); H1=lambda t:np.interp(t,[8,15,22],[1.0,1.36,1.72])
steps(-1,L,lambda t:1.36*(1-.22*st(t)),0,.085,-.12,100); steps(-1,60,lambda t:1.36*H1(t)/1.76*.95,.62,.060,.12,400); steps(R+2,60,lambda t:.70,.4,.045,.2,800)
r=np.random.default_rng(8) # the lights leaving, and coming back
for q in range(120):
    a=r.random(); up=q<70; t=(T['LETGO']+.6+6.5*a) if up else (T['REBORN']+.6+3.0*r.random()); f_=2**((np.array([P(z) for z in ('D6','E6','F#6','A6','B6')])[r.integers(5)]+12*r.integers(2)-69)/12)*440; x=tt(1.4); add(fx,t,np.sin(2*np.pi*f_*x)*np.exp(-x*4.5)*np.clip(x/.01,0,1),.0085*(.4+r.random()),r.random()*1.6-.8)
# the stare: one slow chord that climbs, a heart that slows to your breathing
s0=T['CANVAS']+1; d=T['GREY']-s0; x=tt(d); q=x/d; pad=np.zeros((len(x),2))
for f_,a,on in ((73.42,1,0),(110,.7,0),(146.83,.6,.10),(220,.42,.25),(293.66,.34,.42),(369.99,.26,.56),(440,.22,.68),(587.33,.16,.80),(739.99,.10,.88)):
    e=np.clip((q-on)/.14,0,1)**1.5*a
    for ch in (0,1):
        for dt in (-.35,.35): pad[:,ch]+=e*np.sin(2*np.pi*(f_+dt*(1 if ch else -1)*(.5+f_/600))*x+ch)*.5
pad*=(np.clip(x/3,0,1)*(.28+.72*q**1.6)*np.clip((d-x)/.02,0,1))[:,None]; add(fx,s0,pad,.105)
t=C['look'][0]
while t<T['GREY']-.5: heart(t,.30); t+=1.1+.5*min(1,(t-C['look'][0])/18)
e=(tt(4.8)/4.8)**3; add(fx,T['GREY']-4.8,sweep(4.8,300,6500,61)*e*np.clip((4.8-tt(4.8))/.015,0,1),.16)
for q in ('three','two','one'): x=tt(1.2); add(fx,C[q][0],(np.sin(2*np.pi*293.66*x)+.4*np.sin(2*np.pi*587.3*x))*np.exp(-x*5)*np.clip(x/.004,0,1),.10)
boom(T['GREY'],.55,66,36.7,5)
# off
x=tt(.05); add(dry,T['OFF'],(nz(.05,3)*np.exp(-x*260)*.5+np.sin(2*np.pi*320*x)*np.exp(-x*130)),.20); t=C['agi'][0]+.2
while t<T['OFF']-.6: heart(t,.18); t+=1.6
# ---------------------------------------------------------------- room + mix
n=int(4.2*SR); x=np.arange(n)/SR; ir=np.stack([np.random.default_rng(s).standard_normal(n) for s in (1,2)],1)*np.exp(-x*1.75)[:,None]; ir=lp(hp(ir,180),5200,1); fade=np.clip(x/.018,0,1)[:,None]; ir*=fade; ir/=np.sqrt((ir**2).sum(0))
wet=lambda a:np.stack([signal.fftconvolve(a[:,c],ir[:,c])[:NS] for c in (0,1)],1)
music=S['pno']*.95+S['cel']*.55+S['str']*.80+S['bass']*.75+S['hrn']*.62+S['chr']*.66+S['vln']*.5
rev=S['pno']*.42+S['cel']*.7+S['str']*.42+S['hrn']*.5+S['chr']*.7+S['vln']*.7+S['bass']*.08
with ThreadPoolExecutor(2) as ex: w1,w2=ex.map(wet,(rev,fx))
np.savez(B+'/dbg_levels.npz',m=np.abs(music).max(),f=np.abs(fx).max(),d=np.abs(dry).max())
mix=music*1.0+w1*.55+fx*.85+w2*.34+dry
# silence matters: a hard breath before the impact and before the reveal
g=np.ones(NS); 
def duck(a,b,to=0.,r=.05):
    i,j=int(a*SR),int(b*SR); k=int(r*SR); g[i:j]*=to; g[i-k:i]*=np.linspace(1,to,k); 
duck(im-.34,im,0.0,.25); duck(T['GREY']-.10,T['GREY'],.0,.03); duck(T['OFF']+.06,T['CARD']-.1,0.0,.05); mix*=g[:,None]
auto=[(0,1.5),(12,1.6),(15.5,1),(22,1.05),(24,1.35),(32,1.1),(40,.92),(60,1),(62,1.75),(87,1.7),(92,1.7),(98,1.25),(108,1),(113,1.2),(116,2.5),(134,2.4),(146,2.2),(150,2.3),(160,1.75),(172,1.6),(178,1.1),(196,1),(200.8,.95),(208,1.1),(216,1.7),(229,1.6),(231,2),(238,2)]
# written against the first cut; these pairs carry it to the current one
was=(0,16,22.4,38.4,60.8,88,98.4,115.6,146.4,160.4,172.6,200.8,214.4,228.8,238); now=(0,*(T[k] for k in 'IMPACT GALAXY ROCKET PROOF MIND LOOK WALK LETGO REBORN CANVAS GREY COLLAPSE OFF END'.split()))
auto=[(np.interp(a,was,now),b) for a,b in auto]
mix*=np.interp(np.arange(NS)/SR,*zip(*auto))[:,None]; mix=hp(mix,24); mix*=np.clip((END-np.arange(NS)/SR)/1.6,0,1)[:,None]
# gentle glue + look-ahead limiter
lev=np.sqrt(signal.lfilter([1-np.exp(-1/(SR*.12))],[1,-np.exp(-1/(SR*.12))],(mix**2).mean(1)))+1e-6; th=.12; gr=np.where(lev>th,(lev/th)**(-.38),1); mix*=gr[:,None]; mix*=2.1
pk=np.abs(mix).max(1); L_=int(.006*SR); from scipy.ndimage import maximum_filter1d, uniform_filter1d
gl=np.minimum(1,.84/np.maximum(maximum_filter1d(pk,2*L_+1),1e-6)); gl=uniform_filter1d(gl,L_); mix*=gl[:,None]
wavfile.write(B+'/score.wav',SR,(np.clip(mix,-.98,.98)*32767).astype(np.int16)); print('peak',np.abs(mix).max(),'len',len(mix)/SR)
