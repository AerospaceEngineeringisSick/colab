"""Turns every word in the film into target positions for the points. Writes build/text.bin + build/*.bin"""
import sys, struct, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont
B=sys.argv[1]; os.makedirs(B,exist_ok=True)
F='/usr/share/fonts/'
FONT={'serif':F+'opentype/ebgaramond/EBGaramond12-Regular.otf','serifi':F+'opentype/ebgaramond/EBGaramond12-Italic.otf',
 'mono':F+'truetype/jetbrains-mono/JetBrainsMono-Regular.ttf','sans':F+'opentype/inter/InterDisplay-Medium.otf'}
N=1<<20; CAP=N//8; rng=np.random.default_rng(7)

def sample(alpha,n,ss):
    """n near-evenly spaced picks over an alpha mask (serpentine scan + systematic sampling), x,y in px"""
    a=np.asarray(alpha,np.float64)/255.; h,w=a.shape
    # walk in small vertical strips so neighbours in index are neighbours on the page
    order=np.arange(h*w).reshape(h,w).T.ravel(); flat=a.ravel()[order]; c=np.cumsum(flat); tot=c[-1]
    q=(np.arange(n)+rng.random(n))/n*tot; k=np.searchsorted(c,q).clip(0,h*w-1); o=order[k]
    x=(o%w+rng.random(n))/ss; y=(o//w+rng.random(n))/ss
    return x,y,tot/ss/ss
def render(text,font,size,ss=4,track=0.0,feat=None):
    f=ImageFont.truetype(FONT.get(font,font),int(round(size*ss)))
    if '²' in text and 'Italic' in FONT.get(font,font):  # the italic's superscript is a swash; borrow the roman one
        g=ImageFont.truetype(FONT['serif'],int(round(size*ss))); parts=[(t,f) if t!='²' else (t,g) for t in __import__('re').split('(²)',text) if t]
        L=sum(q.getlength(t) for t,q in parts); asc,desc=f.getmetrics(); im=Image.new('L',(int(L)+12*ss,asc+desc+int(size*ss*.35))); d=ImageDraw.Draw(im); x=4*ss
        for t,q in parts: d.text((x,asc+int(size*ss*.3)),t,fill=255,font=q,anchor='ls'); x+=q.getlength(t)
        return im
    lines=text.split('\\n'); W=[];
    for l in lines: W.append(f.getlength(l,features=feat))
    asc,desc=f.getmetrics(); lh=size*ss*1.18; w=int(max(W))+8*ss; h=int(lh*(len(lines)-1)+asc+desc)+4*ss
    im=Image.new('L',(w,h)); d=ImageDraw.Draw(im)
    for i,l in enumerate(lines): d.text(((w-W[i])/2,i*lh),l,fill=255,font=f,features=feat)
    return im
out=[]
for ln in open(os.path.dirname(os.path.abspath(__file__))+'/captions.txt',encoding='utf8'):
    if ln[0]=='#' or not ln.strip(): continue
    id,t0,t1,ch,font,size,x,y,col,text=ln.rstrip('\n').split('|'); size=float(size); x=float(x); y=float(y)
    if font=='dot':
        r=size*np.sqrt((np.arange(CAP)+.5)/CAP); th=np.arange(CAP)*2.399963; X=x+r*np.cos(th); Y=y+r*np.sin(th); area=np.pi*size*size
    else:
        ss=4; im=render(text,font,size,ss); px,py,area=sample(im,CAP,ss); X=px-im.width/ss/2+x; Y=py-im.height/ss/2+y
        assert im.width/ss<1800,(id,im.width/ss)
    rgb=[float(c) for c in col.split(',')]
    out.append((id,float(t0),float(t1),int(ch),rgb,area,X,Y))
with open(B+'/text.bin','wb') as f:
    f.write(struct.pack('ii',len(out),CAP))
    for id,t0,t1,ch,rgb,area,X,Y in out:
        f.write(struct.pack('16sffi3ff',id.encode(),t0,t1,ch,*rgb,area)); f.write(np.stack([X,Y],1).astype('<f4').tobytes())
print(len(out),'captions')

# --- the prompt, typed by all 2^20 points -------------------------------------------------
P=["You have one chance in an utterly draw dropping video […]","Prove to me, and make me feel, you are AGI."]
ss=4; size=34; f=ImageFont.truetype(FONT['mono'],size*ss); adv=f.getlength('M'); total=sum(map(len,P)); X=[];Y=[];C=[];T=[];Nc=[]
area=[]; masks=[]; k=0
for li,l in enumerate(P):
    for ci,ch in enumerate(l):
        if ch!=' ':
            im=Image.new('L',(int(adv)+16,size*ss*2)); ImageDraw.Draw(im).text((8,8),ch,fill=255,font=f); masks.append((k,li,ci,im)); area.append(np.asarray(im).sum()/255)
        k+=1
    k+=6
cnt=np.floor(np.array(area)/sum(area)*N).astype(int); cnt[0]+=N-cnt.sum()
x0=960-len(P[0])*adv/ss/2
for (k,li,ci,im),n in zip(masks,cnt):
    px,py,_=sample(im,n,ss); X.append(x0+ci*adv/ss+px-2); Y.append(470+li*size*2.1+py-2); C.append(np.full(n,k)); T.append(np.full(n,1. if li==0 and 34<=ci<38 else 0.))
assert P[0][34:38]=='draw',P[0][34:38]
arr=np.stack([np.concatenate(a) for a in (X,Y,C,T)],1).astype('<f4'); assert len(arr)==N
arr.tofile(B+'/prompt.bin'); open(B+'/prompt.meta','w').write(f"{sum(area)/ss/ss} {k} {x0} {adv/ss}\n")

# --- end card -------------------------------------------------------------------------------
im=render("1,048,576 points of light.\\nNone added. None removed.\\nThe colour was yours.",'serif',54,4,feat=["lnum"])
x,y,a=sample(im,N,4); np.stack([x-im.width/8+960,y-im.height/8+540],1).astype('<f4').tofile(B+'/end.bin'); open(B+'/end.meta','w').write(f"{a}\n")

# --- everything you ever wrote down ----------------------------------------------------------
n=F+'truetype/noto/'; S=n+'NotoSerif-Regular.ttf'; SI=n+'NotoSerif-Italic.ttf'; cjk=F+'opentype/noto/NotoSerifCJK-Regular.ttc'; G=FONT['serif']; GI=FONT['serifi']; M=FONT['mono']
R=[(n+'NotoSansCuneiform-Regular.ttf',"𒃻 𒅘 𒁀 𒄿 𒈬 𒊒   𒀭 𒂗 𒆤   𒈗 𒆳 𒆳 𒊏   "),
(GI,"Wish you were here.     sorry I’m late     milk, eggs, bread, candles     Dear Mum,     "),
(S,"μῆνιν ἄειδε θεὰ Πηληϊάδεω Ἀχιλῆος     γνῶθι σεαυτόν     "),
(cjk,"道可道非常道　名可名非常名　　春はあけぼの　　나랏말싸미 듕귁에 달아　　"),
(G,"Shall I compare thee to a summer’s day?     It was the best of times, it was the worst of times     "),
(n+'NotoSansEgyptianHieroglyphs-Regular.ttf',"𓀀 𓂋 𓈖 𓇳 𓆣 𓅓 𓊪 𓏏 𓇯 𓋹 𓍑 𓋴 𓅃 𓆑 𓁹 𓃭 𓈗 𓉐 "),
(SI,"E = mc²     F = ma     PV = nRT     S = k log W     a² + b² = c²     ψ(x, t)     dx/dt = σ(y - x)     "),
(n+'NotoSerifDevanagari-Regular.ttf',"धर्मक्षेत्रे कुरुक्षेत्रे समवेता युयुत्सवः     "),
(M,'int main(void) { printf("hello, world\\n"); }     while (alive) { learn(); }     '),
(n+'NotoNaskhArabic-Regular.ttf',"كان يا ما كان في قديم الزمان     ألف ليلة وليلة     "),
(G,"Hwæt! We Gardena in geardagum     Arma virumque cano     En un lugar de la Mancha     "),
(S,"Все счастливые семьи похожи друг на друга     "),
(n+'NotoSerifHebrew-Regular.ttf',"בראשית ברא אלהים את השמים ואת הארץ     "),
(GI,"I love you.     I miss you.     Happy birthday!     Come home soon.     Thank you for everything.     "),
(n+'NotoSansLinearB-Regular.ttf',"𐀀𐀁𐀂𐀃𐀄 𐀅𐀆𐀇𐀈 𐀊𐀋𐀍 𐀏𐀐𐀑𐀒 𐀓𐀔𐀕 "),
(n+'NotoSerifTamil-Regular.ttf',"யாதும் ஊரே யாவரும் கேளிர்     "),
(G,"The Analytical Engine weaves algebraical patterns just as the Jacquard loom weaves flowers and leaves.     ")]
W=7200; H=150; pts=[]; ar=[]; ims=[]
for path,t in R:
    f=ImageFont.truetype(path,104); L=f.getlength(t); rep=max(1,round(W/L)); im=Image.new('L',(int(L*rep),H)); d=ImageDraw.Draw(im)
    for r in range(rep): d.text((r*L,H*.72),t,fill=255,font=f,anchor='ls')
    im=im.resize((W,H),Image.LANCZOS); ims.append(im); ar.append(np.asarray(im).sum()/255.)
ar=np.array(ar); cnt=np.floor(ar/ar.sum()*N).astype(int); cnt[0]+=N-cnt.sum()
for i,(im,c) in enumerate(zip(ims,cnt)):
    x,y,_=sample(im,c,1); pts.append(np.stack([x/W,y/H,np.full(c,i),np.zeros(c)],1))
np.concatenate(pts).astype('<f4').tofile(B+'/scripts.bin'); open(B+'/scripts.meta','w').write(f"{len(R)}\n")
Image.fromarray(np.vstack([np.asarray(i) for i in ims])[:, :3600]).resize((1800,1275)).save(B+'/scripts.png')

# --- labels for the proof ---------------------------------------------------------------------
L=N//32
with open(B+'/labels.bin','wb') as fh:
    for t in ('c²','a²','b²'):
        im=render(t,'serifi',200,1); x,y,_=sample(im,L,1); np.stack([(x-im.width/2)/200,-(y-im.height/2)/200],1).astype('<f4').tofile(fh)
