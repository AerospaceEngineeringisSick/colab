"""LOST FOOTAGE: a camcorder, a torch, and a hospital corridor that should be empty. 1 unit = 1 m."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *

from skimage.measure import marching_cubes
rng = np.random.default_rng(66)
nt, bg = world(); bg.inputs[1].default_value = 0
# ---------------------------------------------------------------- materials
def peel(name, lo, hi, plaster, line=None):
    """Old paint flaking off plaster, damp stains, grime climbing from the floor."""
    m, nt, b = mat(name); L = nt.links.new; g = node(nt, 'ShaderNodeNewGeometry'); sp = node(nt, 'ShaderNodeSeparateXYZ'); L(g.outputs['Position'], sp.inputs[0]); z = sp.outputs[2]
    def nz(s, d, r=.6):
        n = node(nt, 'ShaderNodeTexNoise'); L(g.outputs['Position'], n.inputs['Vector']); n.inputs['Scale'].default_value = s; n.inputs['Detail'].default_value = d; n.inputs['Roughness'].default_value = r; return n.outputs[0]
    def mixc(f, a, c):
        x = node(nt, 'ShaderNodeMix', data_type='RGBA'); L(f, x.inputs[0])
        for s, v in ((6, a), (7, c)):
            if isinstance(v, tuple): x.inputs[s].default_value = (*v, 1)
            else: L(v, x.inputs[s])
        return x.outputs[2]
    flake = ramp(nt, nz(1.7, 12, .66), [(.555, 0.), (.568, 1.)]); paint = lo
    if line: paint = mixc(ramp(nt, fmath(nt, 'DIVIDE', z, 2.6), [(line / 2.6 - .001, 0.), (line / 2.6, 1.)]), lo, hi)
    c = mixc(flake, paint, plaster); st = ramp(nt, nz(.8, 7, .7), [(.40, (1., 1., 1.)), (.62, (.42, .33, .22))]); c = vmath(nt, 'MULTIPLY', c, st)
    gr = ramp(nt, fmath(nt, 'ADD', z, fmath(nt, 'MULTIPLY', nz(3, 6), .9)), [(.40, (.22, .19, .15)), (.95, (1., 1., 1.))]); L(vmath(nt, 'MULTIPLY', c, gr), b.inputs['Base Color'])
    L(ramp(nt, flake, [(0, .38), (1, .9)]), b.inputs['Roughness']); bump(nt, b, fmath(nt, 'ADD', fmath(nt, 'MULTIPLY', flake, -1.), fmath(nt, 'MULTIPLY', nz(24, 8, .7), .35)), .9, .006); return m
mWall = peel('wall', (.115, .20, .165), (.50, .49, .40), (.42, .37, .31), 1.25); mCeil = peel('ceil', (.50, .48, .42), None, (.20, .17, .13)); mDoor = peel('door', (.17, .22, .20), None, (.16, .10, .06))
mF, nt, b = mat('lino'); L = nt.links.new; tc = node(nt, 'ShaderNodeTexCoord'); ck = node(nt, 'ShaderNodeTexChecker'); ck.inputs['Scale'].default_value = 3.33; L(tc.outputs['Object'], ck.inputs[0]); ck.inputs[1].default_value = (.30, .28, .23, 1); ck.inputs[2].default_value = (.055, .070, .062, 1)
d = ramp(nt, noise(nt, 1.3, 11, .7), [(.36, (.95, .95, .95)), (.60, (.20, .16, .12))]); L(vmath(nt, 'MULTIPLY', ck.outputs[0], d), b.inputs['Base Color']); wet = ramp(nt, noise(nt, .62, 4), [(.53, 0.), (.60, 1.)])
L(ramp(nt, wet, [(0, .46), (1, .03)]), b.inputs['Roughness']); bump(nt, b, fmath(nt, 'MULTIPLY', noise(nt, 40, 8, .7), fmath(nt, 'SUBTRACT', 1., wet)), .5, .004)
mM, nt, b = mat('rust'); b.inputs['Metallic'].default_value = .8; b.inputs['Roughness'].default_value = .5; nt.links.new(ramp(nt, noise(nt, 9, 9, .7), [(.42, (.42, .42, .40)), (.6, (.16, .065, .025))]), b.inputs['Base Color'])
mP, nt, b = mat('paper'); b.inputs['Base Color'].default_value = (.52, .48, .38, 1); b.inputs['Roughness'].default_value = .9
mV, nt, b = mat('vinyl'); nt.links.new(ramp(nt, noise(nt, 6, 9, .7), [(.4, (.15, .16, .15)), (.65, (.10, .035, .02))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .45; bump(nt, b, noise(nt, 14, 6), .6, .015)
# ------------------------------------------------------------------- shell
HW, CH, LEN_ = 1.3, 2.6, 44.; doors = {-1: [3.4, 7.6, 12.4, 17, 22, 28, 34], 1: [5.2, 9.8, 15, 20, 26, 32]}; box = lambda lo, hi: (BV * (np.array(hi, float) - lo) + lo, BF)
walls, frames = [], []
for sd, ys in doors.items():
    y = -3.
    for d in ys + [LEN_ + 1]:
        x0, x1 = sorted((sd * HW, sd * (HW + .18))); walls.append(box((x0, y, 0), (x1, min(d - .5, LEN_), CH + .5)))
        if d < LEN_:
            walls.append(box((x0, d - .5, 2.1), (x1, d + .5, CH + .5))); xf = sorted((sd * (HW - .025), sd * (HW + .20)))
            for a, c in ((-.56, -.49), (.49, .56)): frames.append(box((xf[0], d + a, 0), (xf[1], d + c, 2.17)))
            frames.append(box((xf[0], d - .56, 2.09), (xf[1], d + .56, 2.17)))
            walls.append(box((sd * 4.5 - .1, d - 2, 0), (sd * 4.5 + .1, d + 2, 3))); ang = {(-1, 7.6): 78, (1, 9.8): 25, (-1, 12.4): 100}.get((sd, d), rng.choice([0, 0, 0, 12]))
            dv = np.vstack([box((0, 0, .01), (.045, .97, 2.07))[0], box((-.03, .80, 1.0), (.075, .93, 1.03))[0]]); o = mesh_obj('leaf', dv, BF + [tuple(i + 8 for i in q) for q in BF], mDoor, smooth=False); o.location = (sd * (HW + .10), d - .485, 0); o.rotation_euler = (0, 0, -sd * math.radians(ang))
        y = d + .5
    walls.append(box((min(sd * HW, sd * (HW - .014)), -3, 0), (max(sd * HW, sd * (HW - .014)), 2.8, .12)))
walls.append(box((-2, LEN_, 0), (2, LEN_ + .2, 3))); mesh_obj('walls', *join(walls), mWall, smooth=False); mesh_obj('frames', *join(frames), mDoor, smooth=False)
mesh_obj('floor', [(-5, -3, 0), (5, -3, 0), (5, LEN_, 0), (-5, LEN_, 0)], [(0, 1, 2, 3)], mF, smooth=False)
tl, bars = [], []
for i, y in enumerate(np.arange(-3, LEN_, .6)):
    bars.append(box((-HW, y - .012, CH - .01), (HW, y + .012, CH + .02)))
    for x in np.arange(-HW, HW - .1, .65):
        r = rng.random()
        if r < .17 and y > 1: continue
        v, f = box((0, 0, 0), (.64, .59, .018)); 
        if r > .92: a = rng.uniform(.25, .9); v = np.stack([v[:, 0], v[:, 1] * math.cos(a), v[:, 2] - v[:, 1] * math.sin(a)], 1)
        tl.append((v + [x, y, CH], f))
for x in np.arange(-HW, HW + .1, .65): bars.append(box((x - .012, -3, CH - .008), (x + .012, LEN_, CH + .018)))
mesh_obj('tiles', *join(tl), mCeil, smooth=False); mesh_obj('bars', *join(bars), mM, smooth=False); mesh_obj('slab', *box((-2, -3, 3.1), (2, LEN_, 3.2)), mCeil, smooth=False)
tb = [tube([(x, -3, z), (x, LEN_, z)], r, 12) for x, z, r in ((-.7, 2.88, .06), (-.5, 2.92, .035), (.8, 2.85, .09))]
for i in range(15): y = rng.uniform(2, 30); x = rng.uniform(-1.1, 1.1); l = rng.uniform(.3, 1.3); q = np.linspace(0, 1, 24)[:, None]; tb.append(tube(np.array([x, y, 2.95]) + q * [rng.normal(0, .12), rng.normal(0, .3), -l] + np.sin(q * 5 + i) * [.05, .04, 0], .006, 6))
mesh_obj('pipes', *join(tb), mM)
# debris: plaster chunks, curled paper, an abandoned gurney
iv1, if1 = ico(1); db = []
for i in range(1500):
    sd = rng.choice([-1, 1]); x = sd * (HW - abs(rng.normal(0, .42))); 
    if abs(x) > HW: continue
    s = min(rng.lognormal(math.log(.011), .8), .07); db.append((iv1 * s * rng.uniform(.4, 1.3, 3) * [1, 1, .6] * rng.uniform(.7, 1.2, (len(iv1), 1)) + [x, rng.uniform(.6, 30), s * .3], if1))
mesh_obj('rubble', *join(db), mCeil, smooth=False); pp = []
for i in range(60):
    U, V_ = np.meshgrid(np.linspace(-.5, .5, 8), np.linspace(-.5, .5, 8)); a = rng.uniform(0, 6.28); cx, cy = rng.uniform(-1.1, 1.1), rng.uniform(1.5, 24); z = .004 + rng.uniform(0, .09) * np.clip(U + V_ * rng.uniform(-1, 1), 0, 1) ** 2 + .004 * rng.random()
    X, Y = U * .21, V_ * .297; ix = np.arange(64).reshape(8, 8); pp.append((np.stack([cx + X * math.cos(a) - Y * math.sin(a), cy + X * math.sin(a) + Y * math.cos(a), z], -1).reshape(-1, 3), np.stack([ix[:-1, :-1], ix[:-1, 1:], ix[1:, 1:], ix[1:, :-1]], -1).reshape(-1, 4)))
mesh_obj('paper', *join(pp), mP)
gt = [tube([(x, 0, .72), (x, 1.9, .72)], .018, 10) for x in (0, .62)] + [tube([(0, y, .72), (.62, y, .72)], .014, 8) for y in (0, .5, 1.4, 1.9)] + [tube([(x, y, .72), (x, y, .10)], .014, 8) for x in (0, .62) for y in (.15, 1.75)] + [tube([(x, .15, .25), (x, 1.75, .25)], .010, 8) for x in (0, .62)]
gt += [tube([(x, .35, .72), (x, .36, .98), (x, 1.3, .98), (x, 1.31, .72)], .010, 8) for x in (-.02,)] ; w = np.stack([0 * np.linspace(0, 6.4, 20), .055 * np.cos(np.linspace(0, 6.4, 20)), .055 + .055 * np.sin(np.linspace(0, 6.4, 20))], 1); gt += [tube(w + [x, y, 0], .014, 8) for x in (0, .62) for y in (.15, 1.75)]
G = empty('gurney', (.52, 9.6, 0)); G.rotation_euler = (0, 0, .16); mesh_obj('frame', *join(gt), mM, G)
bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(.60, 1.86, .09), verts=bm.verts); bmesh.ops.bevel(bm, geom=bm.edges[:], offset=.03, segments=4, profile=.5, affect='EDGES'); pm = bpy.data.meshes.new('mat'); bm.to_mesh(pm); bm.free(); pm.materials.append(mV); pm.polygons.foreach_set('use_smooth', [True] * len(pm.polygons)); o = link(bpy.data.objects.new('mat', pm), G); o.location = (.31, .95, .78)
# ------------------------------------------------------------- the patient
def body(caps, vox=.012, k=26.):
    P = np.array([c[:6] for c in caps]); lo = np.minimum(P[:, :3], P[:, 3:]).min(0) - .2; hi = np.maximum(P[:, :3], P[:, 3:]).max(0) + .2; ax = [np.arange(l, h, vox) for l, h in zip(lo, hi)]; Q = np.stack(np.meshgrid(*ax, indexing='ij'), -1); s = np.zeros(Q.shape[:3])
    for x0, y0, z0, x1, y1, z1, r0, r1 in caps:
        a, d = np.array([x0, y0, z0]), np.array([x1 - x0, y1 - y0, z1 - z0]); t = np.clip(((Q - a) @ d) / (d @ d), 0, 1); s += np.exp(-k * (np.linalg.norm(Q - a - t[..., None] * d, axis=-1) - (r0 + (r1 - r0) * t)))
    v, f, _, _ = marching_cubes(np.log(s + 1e-30) / k, 0.); return v * vox + lo, f[:, ::-1].astype(int)
C = [(0, 0, 1.18, 0, .02, 1.72, .115, .125), (-.17, .02, 1.76, .17, .02, 1.76, .055, .055), (0, .02, 1.78, .015, -.03, 1.95, .045, .042), (.02, -.05, 2.04, .025, -.06, 2.13, .078, .092), (.02, -.085, 1.985, .022, -.07, 2.05, .040, .062), (0, 0, 1.0, 0, 0, 1.2, .13, .11)]
for s in (-1, 1):
    C += [(s * .20, .02, 1.75, s * .27, .03, 1.36, .043, .032), (s * .27, .03, 1.36, s * .25, -.10, .96, .031, .021), (s * .25, -.10, .96, s * .245, -.13, .86, .026, .030), (s * .085, 0, 1.02, s * .10, -.02, .55, .075, .046), (s * .10, -.02, .55, s * .10, .03, .08, .042, .028), (s * .10, .03, .05, s * .12, -.13, .025, .035, .022)]
    for j, dx in enumerate((-.030, -.011, .009, .028)): C += [(s * .245 + dx, -.13, .85, s * .245 + dx * 1.7, -.155, .755, .0105, .009), (s * .245 + dx * 1.7, -.155, .755, s * .245 + dx * 1.8, -.135, .66, .009, .006)]
v, f = body(C, k=60.); FIG = empty('fig'); mSk, nt, b = mat('skin'); nt.links.new(ramp(nt, noise(nt, 9, 9, .65), [(.35, (.30, .27, .24)), (.55, (.42, .40, .36)), (.72, (.17, .10, .10))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .42; b.inputs['Subsurface Weight'].default_value = .3; b.inputs['Subsurface Scale'].default_value = .01; bump(nt, b, noise(nt, 60, 7, .7), .5, .004)
mesh_obj('skin', v, f, mSk, FIG)
mGo, nt, b = mat('gown'); nt.links.new(ramp(nt, noise(nt, 3.2, 9, .68), [(.40, (.46, .45, .40)), (.54, (.30, .25, .18)), (.64, (.09, .022, .012))]), b.inputs['Base Color']); b.inputs['Roughness'].default_value = .92; bump(nt, b, noise(nt, 420, 2), .3, .001)
nr, na = 60, 220; t = np.linspace(0, 1, nr)[:, None]; a = np.linspace(0, 2 * np.pi, na, endpoint=False)[None]; amp = .002 + .030 * t ** 1.3; fold = np.sin(a * 9 + 2 * np.sin(a * 2) + t * 1.2) * amp + np.sin(a * 17 + 1.3 + t * 2) * amp * .4; z = 1.80 - t * (1.10 + .05 * np.sin(a * 5) + .03 * np.sin(a * 23)); shd = np.clip(t * 9, 0, 1) ** .5
gv = np.stack([(.10 + .125 * shd + .075 * t + fold) * np.cos(a), (.075 + .075 * shd + .085 * t + fold) * np.sin(a) + .015, z + .02 * np.abs(np.cos(a)) * (1 - shd)], -1).reshape(-1, 3); mesh_obj('gown', gv, [(i * na + j, i * na + (j + 1) % na, (i + 1) * na + (j + 1) % na, (i + 1) * na + j) for i in range(nr - 1) for j in range(na)], mGo, FIG)
mH, nt, b = mat('hair'); b.inputs['Base Color'].default_value = (.006, .005, .005, 1); b.inputs['Roughness'].default_value = .32; hr = []
for i in range(4200):
    a = rng.uniform(0, 6.283); e = math.acos(rng.uniform(.05, .998)); d = np.array([math.sin(e) * math.cos(a), math.sin(e) * math.sin(a), math.cos(e)]); p = np.array([.024, -.055, 2.10]) + d * [.088, .098, .108]; l = rng.uniform(.35, .72); q = np.linspace(0, 1, 12)[:, None]; o_ = np.array([d[0], d[1], 0]) * .035; cl = np.round(a * 6) / 6
    k_ = 20; arc = math.radians(100) - e; n1 = 7; es = np.minimum(e + np.linspace(0, 1, n1) * max(arc, .15), 1.78); top = np.stack([np.sin(es) * d[0] / math.sin(e) * .094, np.sin(es) * d[1] / math.sin(e) * .106, np.cos(es) * .114], 1) + [.024, -.055, 2.10]
    dn = np.linspace(0, 1, k_ - n1 + 1)[1:, None]; fall = top[-1] + dn * [0, -.015 if d[1] < 0 else .03, -l] + np.sin(dn * 6 + cl * 5) * [.012, .010, 0] * dn
    hr.append(tube(np.vstack([top, fall]) + rng.normal(0, .0025, 3), np.linspace(.0017, .0006, k_), 3))
mesh_obj('hair', *join(hr), mH, FIG)
# ----------------------------------------------------- lights + performance
TB = 13.2; mT = emission('tube', (.78, 1, .86), 0, True); em = next(n for n in mT.node_tree.nodes if n.type == 'EMISSION').inputs[1]
mesh_obj('tube', *tube([(-.6, TB, 2.50), (.6, TB, 2.50)], .019, 12), mT); mesh_obj('batten', *box((-.66, TB - .05, 2.525), (.66, TB + .05, 2.59)), mM, smooth=False)
al = bpy.data.lights.new('fluoro', 'AREA'); al.shape = 'RECTANGLE'; al.size = 1.2; al.size_y = .06; al.color = (.74, 1, .84); ao = link(bpy.data.objects.new('fluoro', al)); ao.location = (0, TB, 2.47)
on = {}                                                                          # flicker script: figure is only ever seen in the "on" frames
for a, e in ((10, 11), (14, 14), (31, 33), (52, 52), (55, 58), (74, 75), (128, 131), (134, 134), (138, 152), (164, 165), (170, 181)): on.update({k: 1. for k in range(a, e + 1)})
torch = lambda f: 0. if 183 <= f < 193 or f in (178, 180) else (.35 if f in (160, 161, 176, 196) else 1.)
fk = lambda f: on.get(f, 0.) * (1 if f % 3 else .55)
CUT = 209; cam = camera(26, 5.6); sp1 = spot(cam, 95, (1, .90, .74), 74, (.07, .06, .02), .012, .85); sp2 = spot(cam, 60, (1, .93, .80), 26, (.07, .06, .02), .012, 1.)
step(FIG, 'location', [(-5, (0, 60, 0)), (126, (.12, 15.2, 0)), (155, (0, 60, 0)), (167, (-.18, 10.4, 0)), (183, (0, 60, 0))])
for f in range(192, N + 3): FIG.location = (.05, 7.35 - 1.05 * smooth(193, 203, f), .0); FIG.keyframe_insert('location', frame=f)
FIG.rotation_euler = (.03, .02, 0)
for f in range(-1, N + 3):
    w = 1 - smooth(78, 100, f); y = 5.6 * (min(f, 90) / 90 if f < 78 else smooth(-78, 100, f) if 0 else min(78 + (f - 78) * .6 * w, 90) / 90); ph = f / 24 * 2 * math.pi * 1.55
    loc = Vector((.10 + .035 * math.sin(ph / 2) * w, y, 1.56 + .028 * abs(math.sin(ph / 2)) * w)); pan = smooth(84, 100, f) - smooth(112, 124, f); back = .55 * smooth(172, 192, f); loc.y -= back
    tgt = Vector((-.05 + .06 * math.sin(ph / 2 + .6) * w, y + 6, 1.38 + .05 * math.sin(ph + .5) * w)).lerp(Vector((-1.35, 7.35, 1.30)), pan)
    j = smooth(193, 197, f) * .16 + smooth(166, 170, f) * .02
    tgt += Vector((rng.normal(0, 1) * j * 1.2, 0, rng.normal(0, 1) * j)); tgt.z += .42 * smooth(192, 198, f)
    fall = smooth(200, 208, f); loc.z -= 1.42 * fall ** 1.6; loc.x -= .35 * fall; tgt.z += 1.6 * fall; tgt.x += 1.2 * fall
    shoot(cam, f, loc, tgt, loc + (tgt - loc).normalized() * 3, .022); cam.data.dof.keyframe_insert('focus_distance', frame=f)
    k = torch(f)
    for s, p in ((sp1, 210), (sp2, 340)): s.data.energy = p * k * (1 - .62 * pan) * (.93 + .07 * wob(f / N, 4, 9)); s.data.keyframe_insert('energy', frame=f)
    em.default_value = 34 * fk(f); em.keyframe_insert('default_value', frame=f); al.energy = 62 * fk(f); al.keyframe_insert('energy', frame=f)
fog((-1.28, -1.0, .01), (1.28, 24, 2.58), .014, (.9, .92, .9), aniso=.55)
du = emission('off', (0, 0, 0), 0); mD, nt, b = mat('dust'); b.inputs['Base Color'].default_value = (.8, .78, .72, 1)
for i in range(420):
    o = mesh_obj('mote', iv1 * rng.uniform(.0006, .0018), if1, mD); p = np.array([rng.uniform(-1.2, 1.2), rng.uniform(.3, 9), rng.uniform(.4, 2.4)]); v = rng.normal(0, .0012, 3)
    for f in range(0, N + 20, 40): o.location = p + v * f + .03 * np.sin(f * .03 + p * 9); o.keyframe_insert('location', frame=f)
go(expo=1.2, look=dict(look='vhs', cut=CUT, glitch=[[84, 87, .35], [126, 129, .5], [152, 157, .8], [165, 168, .6], [181, 194, .9], [199, 209, 1.]]), bounces=(6, 3, 3, 1), blur=.6)
