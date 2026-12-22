"""python refs.py  (after build.py)  -> ../reference/*.jpg : painted turnarounds, detail sheets, bone check, size sheet"""
import json, os, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import matplotlib
from preview import scene
import animals
from build import JOBS, OUT, HERE

REF = os.path.join(HERE, '..', 'reference')
TTF = os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data/fonts/ttf/DejaVuSans%s.ttf')
PAPER, INK, SOFT, RED = (241, 238, 230), (38, 36, 33), (105, 100, 92), (196, 62, 38)
TITLE = dict(hypacrosaurus='Hypacrosaurus altispinus', camptosaurus='Camptosaurus dispar')
HUMAN = 1.75


def font(n, bold=False):
    return ImageFont.truetype(TTF % ('-Bold' if bold else ''), n)


def load(n):
    d = np.load(f'/tmp/{n}_full.npz')
    b = np.load(f'/tmp/{n}_base.npz')
    V, F, C = d['V'].astype(float), d['F'], d['C']
    B = b['V'].astype(float)-[0, 0, 4.4]
    VB, FB = np.vstack([V, B]), np.vstack([F, b['F']+len(V)])
    CB = np.vstack([C, np.tile([.10, .075, .05], (len(B), 1))])
    hip = json.load(open(f'{OUT}/{n}_report.json'))['hip_x_mm']
    return V, F, C, VB, FB, CB, hip, B


def shot(V, F, view, col=None, frame=None, res=(1600, 900), n=24):
    p = f'/tmp/ref_{os.getpid()}.png'
    f = scene(V, F, p, view, col=col, frame=frame, res=res, samples=n, clear=True)
    return Image.open(p).convert('RGBA'), f


def sheet(w, h, title, sub):
    im = Image.new('RGB', (w, h), PAPER)
    d = ImageDraw.Draw(im)
    d.text((70, 50), title, INK, font(58, True))
    d.text((72, 128), sub, SOFT, font(29))
    return im, d


def turnaround(n, D):
    V, F, C, VB, FB, CB, hip, B = D
    im, d = sheet(3000, 2780, TITLE[n], f"Paint and form reference, scale 1:{JOBS[n]['scale']}. Colours follow the supplied artwork: nobody knows the real ones.")
    for view, x, y, w, h, cap in (('side', 60, 190, 1440, 720, 'Left side'), ('right', 1500, 190, 1440, 720, 'Right side'),
                                  ('q', 60, 960, 1440, 860, 'Front three-quarter'), ('q2', 1500, 960, 1440, 860, 'Rear three-quarter'),
                                  ('front', 60, 1880, 700, 800, 'Front'), ('back', 760, 1880, 700, 800, 'Back'), ('top', 1500, 1880, 1440, 800, 'Top')):
        a = (V, F, C) if view == 'top' else (VB, FB, CB)
        r, _ = shot(a[0], a[1], view, a[2], res=(w, h))
        im.paste(r, (x, y), r)
        d.text((x+w/2, y+h+6), cap, SOFT, font(27), anchor='ma')
    im.save(f'{REF}/{n}_turnaround.jpg', quality=90)


def details(n, D):
    V, F, C, VB, FB, CB, hip, B = D
    L, top = V[:, 0].min(), V[:, 2].max()
    if n[0] == 'h':
        P = [('side', ([L, -5, 67], [L+38, 5, 96]), 'Head: rounded crest set above the eyes, broad toothless beak'),
             ('side', ([L+75, -20, 48], [L+115, 0, 78]), 'Flank: non-overlapping polygonal tubercles with vertical furrows'),
             ('q', ([L+55, -15, 0], [L+72, -3, 14]), 'Hand: hooves on II and III only, mitten-like pad, no thumb'),
             ('q', ([L+118, -15, 0], [L+148, 0, 17]), 'Foot: three hooved toes on one padded sole'),
             ('under', ([L+75, -12, 35], [L+135, 12, 45]), 'Belly: rows of limpet-shaped cones (known from Corythosaurus)'),
             ('side', ([L+60, -10, 68], [L+130, 10, top+1]), 'Back: skin frill carried above the very tall spines')]
    else:
        P = [('side', ([L, -5, 53], [L+27, 5, 69]), 'Head: low and pointed, bony brow over the eye, no crest'),
             ('side', ([L+48, -20, 34], [L+88, 0, 64]), 'Flank: small pebbly scales (inferred: no body skin is known)'),
             ('q', ([L+44, -15, 10], [L+58, -3, 24]), 'Hand: five fingers, claws on I to III, blunt IV and V'),
             ('q', ([L+72, -15, 0], [L+102, 0, 16]), 'Foot: three working toes plus a small raised first toe'),
             ('q', ([L+8, -6, 44], [L+52, 6, 70]), 'Neck: short bristle mane (speculative, from the artwork)'),
             ('side', ([L+110, -10, 26], [L+175, 10, 68]), 'Tail base: tapering, deep at the base and held off the ground')]
    im, d = sheet(3000, 2720, TITLE[n]+': detail', 'Bare print geometry, exactly as it comes off the plate')
    for i, (view, fr, cap) in enumerate(P):
        x, y = 60+i % 2*1460, 200+i//2*840
        r, _ = shot(V, F, view, None, frame=fr, res=(1420, 760))
        cell = Image.new('RGB', (1420, 760), (214, 210, 200))
        cell.paste(r, (0, 0), r)
        im.paste(cell, (x, y))
        d.text((x+4, y+768), cap, INK, font(29))
    im.save(f'{REF}/{n}_details.jpg', quality=90)


SOURCE = dict(
    hypacrosaurus=dict(femur=(1130, '*'), tibia=(1080, 'AMNH 5272'), metatarsal=(430, 'AMNH 5272'), humerus=(580, 'AMNH 5272'), radius=(700, 'AMNH 5272')),
    camptosaurus=dict(femur=(565, 'YPM 1877'), tibia=(555, 'YPM 1877'), metatarsal=(234, 'USNM 4277'), humerus=(337, 'YPM 1877'), radius=(245, 'YPM 1877')))


def bones(n, D):
    V, F, hip = D[0], D[1], D[6]
    s = JOBS[n]['scale']
    P = (animals.hyp_pose if n[0] == 'h' else animals.cam_pose)()
    im, d = sheet(3000, 1980, TITLE[n]+': bone check', 'Joint centres built into the model, with bone lengths measured between them')
    r, f = shot(V, F, 'side', None, res=(2880, 1250))
    im.paste(r, (60, 170), r)
    seg = {}
    for key, names in (('hindL', ('femur', 'tibia', 'metatarsal')), ('foreL', ('humerus', 'radius'))):
        J = np.array(P[key], float)
        q = f(J*1000/s+[hip, 0, 0])+[60, 170]
        for i, b in enumerate(names):
            seg[b] = np.linalg.norm(J[i+1]-J[i])*1000
            d.line([tuple(q[i]), tuple(q[i+1])], RED, 7)
        for p in q[:len(names)+1]:
            d.ellipse([p[0]-13, p[1]-13, p[0]+13, p[1]+13], PAPER, RED, 6)
        for i, b in enumerate(names):
            m = (q[i]+q[i+1])/2
            d.text((m[0]+24, m[1]), b, RED, font(27, True), anchor='lm', stroke_width=4, stroke_fill=PAPER)
    X = (80, 480, 900, 1240, 1660)
    for x, t in zip(X, ('Bone', 'Published', 'Model', 'Difference', 'Specimen')):
        d.text((x, 1470), t, SOFT, font(29))
    for i, (b, (mm, spec)) in enumerate(SOURCE[n].items()):
        y = 1522+i*58
        for x, t in zip(X, (b.capitalize(), f'{mm} mm', f'{seg[b]:.0f} mm', f'{(seg[b]/mm-1)*100:+.1f} %', spec if spec != '*' else 'Derived: AMNH 5217 tibia is 2 in shorter than its femur')):
            d.text((x, y), t, INK, font(33))
        print(n, b, mm, round(seg[b]), f'{(seg[b]/mm-1)*100:+.1f}%')
    d.text((80, 1840), 'Sources: Brown 1913' if n[0] == 'h' else 'Source: Gilmore 1909', SOFT, font(27))
    d.text((80, 1884), 'Joints are life-size positions scaled to the print. Soft tissue around them is reconstruction.', SOFT, font(27))
    im.save(f'{REF}/{n}_bone_check.jpg', quality=90)


def size(DD):
    im, d = sheet(3000, 2020, 'Size, to one common scale', 'Bar height matches a 1.75 m person. Print Camptosaurus at 66.7 % to get this pairing on the shelf.')
    px = 290                                                       # pixels per metre
    for n, y in (('hypacrosaurus', 1200), ('camptosaurus', 1890)):
        V, F, C = DD[n][:3]
        s = JOBS[n]['scale']
        e = np.ptp(V, axis=0)
        w, h = e[0]*s/1000*px, e[2]*s/1000*px
        r, f = shot(V, F, 'side', C, res=(2700, 1150))
        k = np.ptp(f(np.array([V.min(0), V.max(0)]))[:, 0])/w
        r = r.resize((int(2700/k), int(1150/k)), Image.LANCZOS)
        q = f(np.array([[V[:, 0].min(), 0, 0]]))[0]/k
        im.paste(r, (int(330-q[0]), int(y-q[1])), r)
        d.line([(60, y), (2940, y)], SOFT, 3)
        d.rounded_rectangle([150, y-HUMAN*px, 215, y], 32, (120, 130, 138))
        d.text((182, y-HUMAN*px-12), '1.75 m', SOFT, font(25), anchor='mb')
        d.text((2940, y-150), TITLE[n], INK, font(36, True), anchor='rm')
        d.text((2940, y-102), f'{e[0]*s/1000:.1f} m nose to tail in this pose', SOFT, font(28), anchor='rm')
        d.text((2940, y-60), f'{e[2]*s/1000:.2f} m to top of back', SOFT, font(28), anchor='rm')
    im.save(f'{REF}/size_comparison.jpg', quality=90)


if __name__ == '__main__':
    os.makedirs(REF, exist_ok=True)
    which = sys.argv[1:] or ['hypacrosaurus', 'camptosaurus', 'size']
    for n in which:
        if n == 'size':
            size({k: load(k) for k in TITLE})
        else:
            D = load(n)
            bones(n, D), turnaround(n, D), details(n, D)
