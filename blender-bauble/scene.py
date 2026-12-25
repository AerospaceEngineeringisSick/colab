"""Blue-hour bauble: fully procedural macro shot, Blender 5.3 / Cycles.

  python scene.py --out DIR [--res 1280x720] [--spp 96] [--start 1 --end 120 --step 1]
                  [--gpu HIP|CUDA|OPTIX|METAL] [--save-blend f.blend]
Units: 1 BU = 1 decimetre.
"""
import bpy, bmesh, math, os, sys, argparse
import numpy as np
from mathutils import Vector, Matrix
from scipy.ndimage import gaussian_filter
from skimage.measure import marching_cubes

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
ap = argparse.ArgumentParser()
ap.add_argument('--out', default='frames'); ap.add_argument('--res', default='1280x720')
ap.add_argument('--spp', type=int, default=96)
ap.add_argument('--start', type=int, default=1); ap.add_argument('--end', type=int, default=120)
ap.add_argument('--step', type=int, default=1)
ap.add_argument('--gpu', default=''); ap.add_argument('--save-blend', default='')
A = ap.parse_args(argv)
N = 120
rng = np.random.default_rng(24)
R = .36                                   # bauble radius
PIVOT = Vector((0, 0, .60))               # where the hook meets the branch

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = 24; sc.frame_start = 1; sc.frame_end = N

# ------------------------------------------------------------------ helpers
def link(ob, parent=None):
    sc.collection.objects.link(ob)
    if parent: ob.parent = parent
    return ob

def mesh_obj(name, v, f, mat, parent=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(np.asarray(v).tolist(), [], np.asarray(f).tolist() if isinstance(f, np.ndarray) else f)
    if smooth: me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    me.materials.append(mat); me.update()
    return link(bpy.data.objects.new(name, me), parent)

def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None); o.location = loc
    return link(o, parent)

def mat(name):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree
    return m, nt, next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')

def node(nt, kind, **kw):
    n = nt.nodes.new(kind)
    for k, v in kw.items():
        if k.startswith('i_'): n.inputs[k[2:].replace('_', ' ')].default_value = v
        else: setattr(n, k, v)
    return n

def noise(nt, scale, detail=4, rough=.55, coord='Object'):
    tc = node(nt, 'ShaderNodeTexCoord'); n = node(nt, 'ShaderNodeTexNoise')
    n.inputs['Scale'].default_value = scale; n.inputs['Detail'].default_value = detail
    n.inputs['Roughness'].default_value = rough
    nt.links.new(tc.outputs[coord], n.inputs['Vector']); return n.outputs[0]

def ramp(nt, src, stops):
    r = node(nt, 'ShaderNodeValToRGB'); e = r.color_ramp.elements
    while len(e) < len(stops): e.new(.5)
    for el, (p, c) in zip(e, stops):
        el.position = p; el.color = (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
    nt.links.new(src, r.inputs[0]); return r.outputs[0]

def bump(nt, bsdf, src, strength, dist, prev=None):
    b = node(nt, 'ShaderNodeBump'); b.inputs['Strength'].default_value = strength
    b.inputs['Distance'].default_value = dist
    nt.links.new(src, b.inputs['Height'])
    if prev: nt.links.new(prev, b.inputs['Normal'])
    nt.links.new(b.outputs[0], bsdf.inputs['Normal']); return b.outputs[0]

def emission(name, col, strength, sample=False):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    e = node(nt, 'ShaderNodeEmission'); o = node(nt, 'ShaderNodeOutputMaterial')
    e.inputs[0].default_value = (*col, 1); e.inputs[1].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    m.cycles.emission_sampling = 'AUTO' if sample else 'NONE'
    return m

def ico(sub):
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=sub, radius=1)
    v = np.array([p.co[:] for p in bm.verts]); f = np.array([[q.index for q in p.verts] for p in bm.faces])
    bm.free(); return v, f

def tube(pts, rad, seg=8):
    """Swept tube along a polyline; rad scalar or per-point."""
    P = np.asarray(pts, float); n = len(P); rad = np.broadcast_to(rad, n)
    T = np.gradient(P, axis=0); T /= np.linalg.norm(T, axis=1)[:, None]
    u = np.cross(T[0], [.13, .31, .94]); u /= np.linalg.norm(u); V = []
    for i in range(n):
        u = u - T[i] * u.dot(T[i]); u /= np.linalg.norm(u); w = np.cross(T[i], u)
        a = np.arange(seg) / seg * 2 * np.pi
        V.append(P[i] + rad[i] * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    F = [[i*seg+j, i*seg+(j+1) % seg, (i+1)*seg+(j+1) % seg, (i+1)*seg+j] for i in range(n-1) for j in range(seg)]
    F += [list(range(seg))[::-1], [(n-1)*seg+j for j in range(seg)]]
    return np.vstack(V), F

def join(parts):
    V, F, o = [], [], 0
    for v, f in parts:
        V.append(v); F += [[i + o for i in q] for q in (f.tolist() if isinstance(f, np.ndarray) else f)]; o += len(v)
    return np.vstack(V), F

def wob(t, seed, base=1.):
    r = np.random.default_rng(seed)
    return sum(r.normal() / (k + 1) * math.sin(2 * math.pi * base * (k + 1) * t * r.uniform(.8, 1.2) + r.uniform(0, 6.28)) for k in range(4))

def spline(ctrl, n):
    from scipy.interpolate import CubicSpline
    c = np.array(ctrl, float); return CubicSpline(np.linspace(0, 1, len(c)), c)(np.linspace(0, 1, n))

# ---------------------------------------------------------------- materials
# spruce needles: per-needle colour variation via random-per-island
mN, nt, b = mat('needle')
g = node(nt, 'ShaderNodeNewGeometry')
nt.links.new(ramp(nt, g.outputs['Random Per Island'], [(0, (.010, .030, .012)), (.45, (.020, .058, .020)), (.8, (.036, .085, .030)), (.97, (.075, .085, .022)), (1, (.12, .07, .025))]), b.inputs['Base Color'])
b.inputs['Roughness'].default_value = .38; b.inputs['Specular IOR Level'].default_value = .55
b.inputs['Coat Weight'].default_value = .15; b.inputs['Coat Roughness'].default_value = .25
b.inputs['Subsurface Weight'].default_value = .0
bump(nt, b, noise(nt, 90, 3), .25, .003)

mB, nt, b = mat('bark')
nt.links.new(ramp(nt, noise(nt, 38, 8, .7), [(.3, (.035, .018, .010)), (.55, (.13, .070, .038)), (.75, (.22, .14, .085))]), b.inputs['Base Color'])
b.inputs['Roughness'].default_value = .85; bump(nt, b, noise(nt, 55, 8, .7), .9, .01)

def snow_mat(name, sss):
    m, nt, b = mat(name)
    b.inputs['Base Color'].default_value = (.90, .925, .95, 1)
    b.inputs['Roughness'].default_value = .45; b.inputs['IOR'].default_value = 1.31
    b.inputs['Subsurface Weight'].default_value = sss
    b.inputs['Subsurface Radius'].default_value = (.9, 1.0, 1.15)
    b.inputs['Subsurface Scale'].default_value = .035
    if sss:
        p = bump(nt, b, noise(nt, 60, 6, .75), .55, .012); bump(nt, b, noise(nt, 260, 2, .6), .6, .004, p)
    return m
mS, mG, mP = snow_mat('snow', 1.), snow_mat('snowgrain', 0.), snow_mat('powder', 0.)
gb = next(n for n in mG.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
gb.inputs['Transmission Weight'].default_value = 0; gb.inputs['Roughness'].default_value = .12

# lacquered, silvered glass: metallic body under a sharp clear coat
mR, nt, b = mat('bauble')
b.inputs['Metallic'].default_value = 1
sm = noise(nt, 9, 5, .6)
nt.links.new(ramp(nt, sm, [(.25, (.40, .006, .010)), (.75, (.52, .012, .014))]), b.inputs['Base Color'])
nt.links.new(ramp(nt, noise(nt, 22, 9, .72), [(.40, .055), (.62, .10), (.78, .24)]), b.inputs['Roughness'])
b.inputs['Coat Weight'].default_value = 1; b.inputs['Coat Roughness'].default_value = .02; b.inputs['Coat IOR'].default_value = 1.5
p = bump(nt, b, noise(nt, 5, 2, .4), .10, .02)                                   # hand-blown unevenness

mW, nt, b = mat('water')
b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.333; b.inputs['Roughness'].default_value = 0

mC, nt, b = mat('cap')
b.inputs['Metallic'].default_value = 1; b.inputs['Base Color'].default_value = (.86, .58, .25, 1)
nt.links.new(ramp(nt, noise(nt, 45, 8, .7), [(.35, .16), (.7, .42)]), b.inputs['Roughness'])
bump(nt, b, noise(nt, 30, 6), .25, .006)

mCu, nt, b = mat('copperwire')
b.inputs['Metallic'].default_value = 1; b.inputs['Base Color'].default_value = (.80, .42, .22, 1); b.inputs['Roughness'].default_value = .3
mE, nt, b = mat('epoxy')
b.inputs['Transmission Weight'].default_value = 1; b.inputs['IOR'].default_value = 1.5; b.inputs['Roughness'].default_value = .06
mL = emission('led', (1, .50, .16), 800, True)
mK, nt, b = mat('dark'); b.inputs['Base Color'].default_value = (.012, .013, .017, 1); b.inputs['Roughness'].default_value = .7

# ------------------------------------------------------------------- spruce
def needles(P, dens, length, r0):
    """Vectorised spruce needles spiralling round polyline P."""
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]
    n = int(s[-1] * dens); t = np.sort(rng.uniform(0, s[-1], n))
    C = np.stack([np.interp(t, s, P[:, k]) for k in range(3)], 1)
    T = np.stack([np.interp(t, s, np.gradient(P[:, k], s)) for k in range(3)], 1); T /= np.linalg.norm(T, axis=1)[:, None]
    side = np.cross(T, [0, 0, 1.]); side /= np.linalg.norm(side, axis=1)[:, None]; up = np.cross(side, T)
    a = np.arange(n) * 2.39996 + rng.normal(0, .35, n)
    rad = np.cos(a)[:, None] * side + np.sin(a)[:, None] * up
    rad = rad + up * .28; rad /= np.linalg.norm(rad, axis=1)[:, None]
    frac = t / s[-1]; el = np.radians(rng.normal(56, 9, n)) * (1 - .55 * frac ** 5)
    D = np.cos(el)[:, None] * T + np.sin(el)[:, None] * rad + rng.normal(0, .07, (n, 3)); D /= np.linalg.norm(D, axis=1)[:, None]
    L = length * rng.normal(1, .13, n) * (1 - .35 * frac ** 6) * np.clip(.6 + frac * 6, 0, 1)
    X = np.cross(D, rad); X /= np.linalg.norm(X, axis=1)[:, None]; Y = np.cross(X, D)
    bend = rng.normal(.10, .07, n)
    V = []; prof = [(0, .45), (.08, .9), (.45, 1), (.8, .8), (.95, .4), (1, .04)]
    w = .0085 * rng.normal(1, .12, n)
    for u, r in prof:
        c = C + rad * r0 + D * (L * u)[:, None] + T * (bend * L * u * u)[:, None]
        for sx, sy in ((1, 0), (0, .62), (-1, 0), (0, -.62)):
            V.append(c + X * (w * r * sx)[:, None] + Y * (w * r * sy)[:, None])
    V = np.stack(V, 1).reshape(-1, 3); k = len(prof)
    q = [[i*4+j, i*4+(j+1) % 4, (i+1)*4+(j+1) % 4, (i+1)*4+j] for i in range(k-1) for j in range(4)]
    F = (np.arange(n)[:, None, None] * k * 4 + np.array(q)[None]).reshape(-1, 4)
    tips = C + rad * r0 + D * (L * .55)[:, None]
    return V, F, tips

def branch(ctrl, twigs, dens=170, nl=.17):
    """twigs: list of (t, side, length, droop). returns needle, bark geometry + snow seeds"""
    P = spline(ctrl, 80); NV, NF, BK, seeds, tips, o = [], [], [], [], [], 0
    lines = [(P, np.linspace(.040, .013, 80))]
    for t, sd, ln, dr in twigs:
        i = int(t * 79); T = P[min(i+1, 79)] - P[max(i-1, 0)]; T /= np.linalg.norm(T)
        S = np.cross(T, [0, 0, 1]); S /= np.linalg.norm(S)
        d = T * .72 + S * sd * .70 + np.array([0, 0, dr]); d /= np.linalg.norm(d)
        u = np.linspace(0, 1, 30)[:, None]
        q = P[i] + d * ln * u + T * .16 * ln * u**2 + np.array([0, 0, -.10 * ln]) * u**2 + rng.normal(0, .02, 3) * np.sin(3 * u) * ln
        lines.append((q, np.linspace(.017, .008, 30)))
        for tt in ((.35, .6) if ln > .7 else ()):
            for s2 in (-1, 1):
                j = int(tt * 29); d2 = d * .75 + S * s2 * .62 * (1 if abs(sd) else 1) + T * .2 * -s2; d2 /= np.linalg.norm(d2)
                l2 = ln * .42 * rng.uniform(.8, 1.2)
                lines.append((q[j] + d2 * l2 * np.linspace(0, 1, 18)[:, None] + np.array([0, 0, -.08 * l2]) * np.linspace(0, 1, 18)[:, None]**2, np.linspace(.010, .006, 18)))
    for q, r in lines:
        BK.append(tube(q, r, 8)); v, f, tp = needles(q, dens, nl, float(r.mean()) * .8)
        NV.append(v); NF.append(f + o); o += len(v); seeds.append(q); tips.append(tp)
    return (np.vstack(NV), np.vstack(NF)), join(BK), seeds, np.vstack(tips)

SWAY = empty('sway', (-2.6, .5, .5))
def at_sway(ob):
    ob.parent = SWAY; ob.matrix_parent_inverse = Matrix.Translation(-SWAY.location); return ob

hero = branch([(-2.6, .55, .50), (-1.5, .25, .66), (-.6, .05, .665), (0, 0, .625), (.7, -.06, .56), (1.35, -.16, .42)],
    [(.22, 1, 1.05, -.10), (.27, -1, 1.0, -.05), (.40, -1, .85, .02), (.42, 1, .95, -.06), (.54, 1, .80, -.04), (.57, -1, .90, .06),
     (.70, 1, .62, -.10), (.73, -1, .68, .05), (.84, -1, .42, 0), (.86, 1, .40, -.08), (.93, 1, .24, 0), (.94, -1, .22, 0)])
(nv, nf), bark, seeds, tips = hero
at_sway(mesh_obj('needles', nv, nf, mN)); at_sway(mesh_obj('bark', *bark, mB))
# second, lower bough behind (soft focus depth) and one brushing the lens on the left
for nm, c, tw in (('back', [(2.9, 2.2, .9), (1.9, 1.9, .55), (.9, 1.6, .10), (.35, 1.45, -.25)], [(.2, 1, .9, 0), (.3, -1, .9, 0), (.5, 1, .7, 0), (.55, -1, .75, 0), (.75, 1, .4, 0), (.78, -1, .4, 0)]),
                  ('front', [(-1.7, -2.0, -.02), (-1.15, -2.08, .14), (-.76, -2.15, .27), (-.47, -2.2, .33)], [(.35, 1, .42, .06), (.45, -1, .40, .1), (.72, 1, .22, .05), (.75, -1, .22, .05)])):
    (v, f), bk, sd, tp = branch(c, tw); fsd, ftp = sd, tp; mesh_obj(nm, v, f, mN); mesh_obj(nm + 'bark', *bk, mB)

# --------------------------------------------------------------------- snow
def snowify(seeds, tips, lo, hi, vox, name, needle_ob, parent=True, cover=.35):
    lo, hi = np.array(lo, float), np.array(hi, float); dim = ((hi - lo) / vox).astype(int)
    pts = []
    for k, q in enumerate(seeds):
        ln = np.linalg.norm(np.diff(q, axis=0), axis=1).sum(); n = int(ln * 2600)
        u = rng.uniform(.04, .97, n); s = np.linspace(0, 1, len(q))
        c = np.stack([np.interp(u, s, q[:, i]) for i in range(3)], 1)
        ph = rng.uniform(0, 6.28, 3)
        a = np.sin(u * ln * 3.1 + ph[0]) + .6 * np.sin(u * ln * 7.7 + ph[1]) + .3 * np.sin(u * ln * 17 + ph[2]) + cover
        keep = a > rng.uniform(-.2, .5, n); c = c[keep]; am = np.clip(a[keep], .2, 1.7)
        T = q[-1] - q[0]; S = np.cross(T, [0, 0, 1]); S /= np.linalg.norm(S)
        lat = rng.normal(0, .048, len(c)) * am ** .5
        c = c + S * lat[:, None]; c[:, 2] += .045 + rng.uniform(0, .055, len(c)) * am - 5.5 * lat ** 2
        # keep the hook area clear
        pts.append(c[np.hypot(c[:, 0], c[:, 1]) > .055])
    def splat(p, sig):
        i = ((p - lo) / vox).astype(int); ok = ((i > 4) & (i < dim - 5)).all(1); g = np.zeros(dim, 'f4')
        np.add.at(g, tuple(i[ok].T), 1); return gaussian_filter(g, sig) * (sig * 2.507) ** 3
    g = splat(np.vstack(pts), .026 / vox) / 9.5
    up = tips[rng.random(len(tips)) < .16] + [0, 0, .008]                         # crumbs caught in needles
    cr = np.vstack([up + rng.normal(0, .008, up.shape) for _ in range(5)])
    g += splat(cr, .0105 / vox) / 4.2
    n1 = gaussian_filter(rng.normal(0, 1, dim).astype('f4'), 1.6); n1 /= n1.std()
    n2 = gaussian_filter(rng.normal(0, 1, dim).astype('f4'), 4.0); n2 /= n2.std()
    g *= np.exp(.10 * n1 + .17 * n2)
    v, f, nrm, _ = marching_cubes(g, 1.0); v = v * vox + lo
    ob = mesh_obj(name, v, f[:, ::-1].astype(int), mS)
    if parent: at_sway(ob)
    # loose ice grains frosting the surface
    tri = v[f]; ar = np.linalg.norm(np.cross(tri[:, 1] - tri[:, 0], tri[:, 2] - tri[:, 0]), axis=1) / 2
    cnt = int(min(ar.sum() * 34000, 190000)); pick = rng.choice(len(f), cnt, p=ar / ar.sum())
    w = rng.dirichlet((1, 1, 1), cnt); c = (tri[pick] * w[:, :, None]).sum(1)
    grains(c, rng.lognormal(math.log(.0021), .42, cnt), name + '_grains', parent)
    # buried needles whose tips barely break the surface read as specks: drop most of them
    me = bpy.data.objects[needle_ob].data; nvv = np.empty(len(me.vertices) * 3, 'f4'); me.vertices.foreach_get('co', nvv); nvv = nvv.reshape(-1, 24, 3)
    def inside(p):
        i = np.clip(((p - lo) / vox).astype(int), 0, dim - 1); return g[tuple(i.T)] > 1
    n = len(nvv); mid = nvv[:, 8:12].mean(1); q80 = nvv[:, 12:16].mean(1)
    keep = ~(inside(mid) & (inside(q80) | (rng.random(n) < .8)))
    V2 = nvv[keep].reshape(-1, 3); q = [[i*4+j, i*4+(j+1) % 4, (i+1)*4+(j+1) % 4, (i+1)*4+j] for i in range(5) for j in range(4)]
    F2 = (np.arange(keep.sum())[:, None, None] * 24 + np.array(q)[None]).reshape(-1, 4)
    m2 = bpy.data.meshes.new(needle_ob); m2.from_pydata(V2.tolist(), [], F2.tolist()); m2.polygons.foreach_set('use_smooth', [True] * len(m2.polygons)); m2.materials.append(mN)
    bpy.data.objects[needle_ob].data = m2
    print(name, len(v), 'verts', cnt, 'grains')

def grains(c, r, name, sway, m=None):
    bv, bf = ico(1); bf = bf[:, :]; n = len(c)
    q = rng.normal(0, 1, (n, 4)); q /= np.linalg.norm(q, axis=1)[:, None]; w, x, y, z = q.T
    M = np.stack([1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w), 2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w), 2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)], 1).reshape(n, 3, 3)
    sc3 = rng.uniform(.45, 1.35, (n, 1, 3)) * r[:, None, None]
    V = np.einsum('nij,nkj->nki', M, (bv[None] * rng.uniform(.8, 1.15, (n, len(bv), 1))) * sc3) + c[:, None]
    F = (np.arange(n)[:, None, None] * len(bv) + bf[None]).reshape(-1, 3)
    ob = mesh_obj(name, V.reshape(-1, 3), F, m or mG, smooth=False)
    if sway: at_sway(ob)
snowify(seeds, tips, (-2.0, -1.0, .2), (1.6, 1.1, 1.0), .0085, 'snow', 'needles')
snowify(fsd, ftp, (-1.9, -2.7, -.2), (-.2, -1.6, .8), .0085, 'fsnow', 'front', False, .1)

# ------------------------------------------------------------------- bauble
SW = at_sway(empty('swing', PIVOT)); SPIN = empty('spin', (0, 0, -.73), SW)
def rev(prof, seg, ribs=0, amp=0):
    V = []; a = np.arange(seg) / seg * 2 * np.pi
    for r, z, k in prof:
        rr = r + amp * k * np.cos(a * ribs); V.append(np.stack([rr * np.cos(a), rr * np.sin(a), np.full(seg, z)], 1))
    n = len(prof); F = [[i*seg+j, i*seg+(j+1) % seg, (i+1)*seg+(j+1) % seg, (i+1)*seg+j] for i in range(n-1) for j in range(seg)]
    return np.vstack(V), F
th = np.linspace(math.pi - 1e-3, .20, 120)
bz = lambda t: (R * math.sin(t) * 1.0, R * math.cos(t) * (1.0 if math.cos(t) > 0 else 1.015), 0)
mesh_obj('ball', *rev([bz(t) for t in th] + [(.066, R * .995, 0), (.062, R + .03, 0)], 192), mR, SPIN)
mesh_obj('capm', *rev([(.0835, R - .021, 1), (.0845, R - .018, 1), (.080, R + .005, .9), (.077, R + .035, .8), (.074, R + .052, .5), (.066, R + .060, .1), (.040, R + .064, 0), (.0005, R + .065, 0)], 240, 30, .0028), mC, SPIN)
a = np.linspace(-.35, math.pi + .35, 40)
mesh_obj('loop', *tube(np.stack([.030 * np.cos(a), 0 * a, R + .088 + .032 * np.sin(a)], 1), .0048, 12), mC, SPIN)
hk = spline([(.0, .012, R-.018), (.0, -.004, R-.022), (.0, -.016, R-.008), (.002, -.010, R+.05), (.003, -.008, R+.13), (.004, -.036, R+.205), (.004, -.045, R+.262), (.003, -.005, R+.292), (.002, .040, R+.27), (.002, .046, R+.235)], 70)
mesh_obj('hook', *tube(hk, .0042, 10), mCu, SW, True).location = (0, 0, -.60)

# condensation beads, dense near the bottom + larger merged ones
bv, bf = ico(3); parts = []; placed = np.zeros((0, 4))
for i in range(5200):
    d = rng.normal(0, 1, 3); d /= np.linalg.norm(d)
    if d[2] > .93 or d[1] > .45: continue
    r = min(rng.lognormal(math.log(.0042), .62), .020)
    patch = math.sin(d[0] * 4 + 1) + math.sin(d[2] * 5 - .5) + math.sin(d[0] * 9 + d[2] * 7)
    if r < .009 and patch < rng.uniform(-1.4, 1.6): continue
    p0 = d * R
    if len(placed) and (np.linalg.norm(placed[:, :3] - p0, axis=1) < (placed[:, 3] + r) * 1.08).any(): continue
    placed = np.vstack([placed, [*p0, r]])
    dn = np.array([0, 0, -1.]) - d * -d[2]; dn /= max(np.linalg.norm(dn), 1e-6); s = np.cross(d, dn)
    sag = 1 + min(r * 22, .45) * np.linalg.norm([d[0], d[1]])
    a = np.arctan2(bv[:, 1], bv[:, 0]); wv = 1 + .07 * np.cos(2 * a + rng.uniform(0, 6)) + .05 * np.cos(3 * a + rng.uniform(0, 6))
    v = p0 + (bv[:, :1] * dn * sag + bv[:, 1:2] * s) * (r * wv)[:, None] + bv[:, 2:] * d * r * .52
    parts.append((v, bf))
mesh_obj('beads', *join(parts), mW, SPIN); print('beads', len(parts))
# one runaway drop sliding down the front, plus the hanging drop at the south pole
RUN = empty('run', (0, 0, 0), SPIN); r = .021
v = np.stack([bv[:, 0] * r, -R - bv[:, 1] * -r * .5, bv[:, 2] * r * np.where(bv[:, 2] > 0, 1.9, 1.05)], 1)
v[:, 0] *= np.where(bv[:, 2] > 0, 1 - .45 * bv[:, 2], 1); mesh_obj('runner', v, bf, mW, RUN)
v = np.stack([bv[:, 0] * .022, bv[:, 1] * .022, -R * 1.015 - .004 + bv[:, 2] * .026], 1); mesh_obj('hang', v, bf, mW, SPIN)
# crumbs of snow on the shoulder of the bauble
d = rng.normal(0, 1, (150000, 3)); d[:, 2] = abs(d[:, 2]); d /= np.linalg.norm(d, axis=1)[:, None]
an = np.arccos(d[:, 2]); az = np.arctan2(d[:, 1], d[:, 0])
k = rng.random(len(d)) < np.clip(1.5 - (an - .23) / (.20 + .11 * np.sin(az * 2 + 1) + .07 * np.sin(az * 5)), 0, 1) ** 2.2
d = d[k & (an > .22)]; lay = rng.random(len(d)) ** 2 * .017 * np.clip(1.6 - np.arccos(d[:, 2]) / .36, .1, 1) * (.6 + .4 * np.sin(np.arctan2(d[:, 1], d[:, 0]) * 7 + d[:, 2] * 40))
grains(d * (R + lay + .001)[:, None], rng.lognormal(math.log(.0036), .4, len(d)), 'ballsnow', False, mP); bpy.data.objects['ballsnow'].parent = SPIN

# ------------------------------------------------------------- fairy lights
P = spline([(-2.6, .55, .50), (-1.5, .25, .66), (-.6, .05, .665), (0, 0, .625), (.7, -.06, .56), (1.35, -.16, .42)], 400)
u = np.linspace(0, 1, 400); wr = 2 * np.pi * u * 6.5 + 1.0; rr = .075 + .03 * np.sin(u * 40)
W = P + np.stack([0 * u, np.cos(wr) * rr, np.sin(wr) * rr], 1); W[:, 0] += .05 * np.sin(u * 55)
at_sway(mesh_obj('wire', *tube(W, .0045, 8), mCu))
iv, if_ = ico(3); LED = []
for x0, y0, z0, dv in ((-1.02, -.20, .50, (-.25, -.35, -.9)), (-.52, -.34, .56, (.25, -.5, -.8)), (.40, -.30, .47, (.35, -.45, -.8)),
                       (.84, -.36, .40, (-.2, -.5, -.85)), (.12, .42, .52, (.1, .3, -.9)), (-.78, .50, .55, (0, .3, -.9))):
    p0 = np.array([x0, y0, z0]); D = Vector(dv).normalized(); M = np.array(D.to_track_quat('Z', 'Y').to_matrix())
    root = W[np.argmin(abs(W[:, 0] - x0 + .05))]
    for off in (-.005, .005): at_sway(mesh_obj('lead', *tube(spline([root, (root + p0) / 2 + [off * 3, -.02, .05], p0 - np.array(D) * .03 + [off, 0, 0], p0 + np.array(D) * .02 + [off * .6, 0, 0]], 40), .0032, 8), mCu))
    sh = np.stack([iv[:, 0] * .026, iv[:, 1] * .026, iv[:, 2] * np.where(iv[:, 2] > 0, .042, .030) + .03], 1)
    bo = at_sway(mesh_obj('bulb', sh @ M.T + p0, if_, mE)); bo.visible_shadow = False; LED.append(p0 + np.array(D) * .032)
    at_sway(mesh_obj('led', iv * .0075 + LED[-1], if_, mL))

# distant bokeh: a lit tree, swags of bulbs, house lights. (seen by lens and by the bauble)
cols = [((1, .46, .13), 26), ((1, .55, .20), 20), ((1, .38, .09), 24), ((1, .13, .05), 20), ((.25, .55, 1), 12)]
mats = [emission(f'bk{i}', c, s) for i, (c, s) in enumerate(cols)]
bp = [[] for _ in cols]; sv, sf = ico(2)
def bulb(p, r, k): bp[k].append((sv * r + np.array(p), sf))
for i in range(120):                                                              # tree, left of frame
    h = rng.uniform(0, 1) ** .8; a = i * 2.39996; rad = 5.0 * (1 - h) + .1
    if math.sin(a) > -.35: bulb((-7.5 + rad * math.cos(a), 32 - rad * math.sin(a), -9 + 17 * h), .115, rng.choice(5, p=[.42, .3, .16, .08, .04]))
for y0, z0, x0, x1, sag, n in ((24, 3.6, -8, 9, 1.6, 15), (38, 3.2, -2, 16, 2.2, 15), (55, -.8, -4, 26, 2.0, 17)):
    for t in np.linspace(0, 1, n): bulb((x0 + (x1-x0)*t + rng.normal(0, .12), y0 + rng.normal(0, .8), z0 - sag * 4 * t * (1-t) + rng.normal(0, .08)), y0 * .0042, rng.choice(3))
for y0, z0, sag in ((-14, 9, 2.0), (-22, 12, 3)):                                  # strings behind the camera -> reflections
    for t in np.linspace(0, 1, 22): bulb((-16 + 32 * t, y0, z0 - sag * 4 * t * (1-t)), .16, rng.choice(3))
for k, q in enumerate(bp):
    if q: mesh_obj(f'bokeh{k}', *join(q), mats[k])
# dark conifers to anchor the lights
def cone(x, y, z, h, w):
    a = rng.uniform(0, 6.28, 900); t = rng.uniform(0, 1, 900) ** .7; V = []; F = []
    for i in range(900):
        rad = w * (1 - t[i]) * (1 - .25 * ((t[i] * 9) % 1)); c = np.array([x, y, z + h * t[i]]); o = np.array([math.cos(a[i]), math.sin(a[i]), -.35])
        s = np.array([-o[1], o[0], 0]) * (.05 * h); e = c + o * rad; V += [c, e + s, e - s]; F.append([3*i, 3*i+1, 3*i+2])
    return np.array(V), F
mT, nt, b = mat('farfir'); b.inputs['Roughness'].default_value = .9
nt.links.new(ramp(nt, noise(nt, .9, 4), [(.42, (.010, .020, .014)), (.62, (.30, .35, .42))]), b.inputs['Base Color'])
mesh_obj('trees', *join([cone(-7.5, 33.5, -10, 19, 4.4), cone(9, 60, -13, 27, 8), cone(-20, 70, -13, 30, 9), cone(19, 75, -13, 25, 8), cone(1.5, 95, -13, 25, 8), cone(-15, -40, -13, 30, 9), cone(17, -45, -13, 34, 10)]), mT, smooth=False)

# warm house window behind-left of camera: key light AND the reflection
mWin = emission('window', (1, .58, .26), 15, True)
nt = mWin.node_tree; em = next(n for n in nt.nodes if n.type == 'EMISSION')
nt.links.new(ramp(nt, noise(nt, .55, 3, .5), [(.3, (1, .43, .14)), (.7, (1, .72, .42))]), em.inputs[0])
V, F = [], []
for ix in range(3):
    for iz in range(4):
        x, z = ix * 2.35, iz * 2.2; o = len(V); V += [(x, 0, z), (x + 2.15, 0, z), (x + 2.15, 0, z + 2.0), (x, 0, z + 2.0)]; F.append([o, o+1, o+2, o+3])
w = mesh_obj('window', np.array(V) - [3.4, 0, 4.3], F, mWin, smooth=False); w.location = (-9.5, -10.5, 3.6)
w.rotation_euler = (Vector((0, 0, 0)) - w.location).to_track_quat('Y', 'Z').to_euler()

# ------------------------------------------------------------------ snowfall
fl = []
for i in range(5):
    pr = []
    for j in range(rng.integers(4, 9)): v0, f0 = ico(1); pr.append((v0 * rng.uniform(.25, .7) * rng.uniform(.4, 1.2, 3) + rng.normal(0, .5, 3) * [1, 1, .5], f0))
    v, f = join(pr); me = bpy.data.meshes.new('flake'); me.from_pydata(v.tolist(), [], f); me.materials.append(mG); fl.append(me)
for i in range(3000):
    y = -2.6 + 30 * rng.random() ** 1.5; half = (y + 5.2) * .24
    vz = rng.normal(.062, .010); vx = rng.normal(.012, .006)
    o = link(bpy.data.objects.new('flake', fl[i % 5])); o.scale = [rng.lognormal(math.log(.0095), .35)] * 3
    x0 = rng.uniform(-half - vx * N, half); z0 = rng.uniform(-half * .6, half * .7 + vz * N); ph, am = rng.uniform(0, 6.28), rng.uniform(.01, .07)
    r0 = rng.uniform(0, 6.28, 3); dr = rng.normal(0, .035, 3)
    for f in range(-4, N + 14, 9):
        o.location = (x0 + vx * f + am * math.sin(f * .05 + ph), y + am * math.cos(f * .043 + ph), z0 - vz * f + .02 * math.sin(f * .09 + ph))
        o.rotation_euler = r0 + dr * f
        o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', frame=f)

# -------------------------------------------------------------------- camera
cam = bpy.data.cameras.new('cam'); cam.lens = 72; cam.clip_start = .02; cam.clip_end = 2000
cam.dof.use_dof = True; cam.dof.aperture_blades = 9; cam.dof.aperture_rotation = .3
cam.dof.aperture_fstop = .62            # = f/6.2 at this scale (1 BU = 10 cm)
CAM = link(bpy.data.objects.new('cam', cam)); sc.camera = CAM
# the photographer, so the bauble has someone to look at
ph = []
for c, s in (((0, -1.3, .75), (.85, .95, 1.1)), ((0, -1.35, 1.35), (.95, 1.0, .75)), ((0, -1.7, -2.6), (2.2, 1.2, 3.0)), ((0, -1.6, -6.5), (1.8, 1.2, 4)), ((-1.7, -1.2, -1.5), (.6, 1.1, 1.5)), ((1.7, -1.2, -1.5), (.6, 1.1, 1.5)),
             ((-.8, -.45, -.5), (.75, .5, .5)), ((.8, -.45, -.5), (.75, .5, .5)), ((0, -.42, .02), (.72, .25, .5))): ph.append((iv * s + np.array(c), if_))
PH = mesh_obj('photographer', *join(ph), mK); PH.visible_camera = False

for f in range(-1, N + 3):
    t = f / N; e = t * t * (3 - 2 * t)
    CAM.location = (-.30 + .34 * e + .010 * wob(t, 1, 2.2), -5.15 + .55 * e + .010 * wob(t, 2, 1.3), 1.02 - .22 * e + .009 * wob(t, 3, 2.4))
    tgt = Vector((-.10 + .03 * e + .006 * wob(t, 4, 2.6), 0, .150 - .040 * e + .006 * wob(t, 5, 2.1)))
    q = (tgt - CAM.location).to_track_quat('-Z', 'Y'); CAM.rotation_mode = 'QUATERNION'; CAM.rotation_quaternion = q
    CAM.keyframe_insert('location', frame=f); CAM.keyframe_insert('rotation_quaternion', frame=f)
    PH.location = CAM.location + Vector((0, -.35, 0)); PH.keyframe_insert('location', frame=f)
    # rack focus: foreground needles -> bauble front surface, with a tiny human overshoot
    k = min(max((f - 14) / 34, 0), 1); k = k * k * (3 - 2 * k)
    k += .035 * math.sin(min(max((f - 40) / 22, 0), 1) * math.pi)
    yf = -2.15 * (1 - k) + -.27 * k; fw = q @ Vector((0, 0, -1))
    cam.dof.focus_distance = (yf - CAM.location.y) * fw.y; cam.dof.keyframe_insert('focus_distance', frame=f)
    SWAY.rotation_euler = (.004 * wob(t, 6, 1), .0035 * wob(t, 7, 1.2), .003 * wob(t, 8, 1)); SWAY.keyframe_insert('rotation_euler', frame=f)
    dmp = math.exp(-t * .5)
    SW.rotation_euler = (.030 * dmp * math.sin(f * .088 + .6), .050 * dmp * math.sin(f * .083), 0); SW.keyframe_insert('rotation_euler', frame=f)
    SPIN.rotation_euler = (0, 0, .30 * math.sin(f * .021 - .8)); SPIN.keyframe_insert('rotation_euler', frame=f)
    s = min(max((f - 46) / 58, 0), 1); s = s ** 1.7 + .035 * math.sin(s * 19) * s * (1 - s)      # stick-slip slide
    RUN.rotation_euler = (-.42 + 1.30 * s, 0, .30 + .05 * math.sin(s * 9)); RUN.rotation_mode = 'XYZ'; RUN.keyframe_insert('rotation_euler', frame=f)

# --------------------------------------------------------------------- world
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True; nt = wd.node_tree
bg = next((n for n in nt.nodes if n.type == 'BACKGROUND'), None) or node(nt, 'ShaderNodeBackground')
out = next((n for n in nt.nodes if n.type == 'OUTPUT_WORLD'), None) or node(nt, 'ShaderNodeOutputWorld'); nt.links.new(bg.outputs[0], out.inputs[0])
env = node(nt, 'ShaderNodeTexEnvironment')
env.image = bpy.data.images.load(os.path.join(bpy.utils.resource_path('LOCAL'), 'datafiles/studiolights/world/sunset.exr')); env.interpolation = 'Cubic'
tc = node(nt, 'ShaderNodeTexCoord'); mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, math.radians(-128))
nt.links.new(tc.outputs['Generated'], mp.inputs[0]); nt.links.new(mp.outputs[0], env.inputs[0])
def vm(op, a, b_):
    n = node(nt, 'ShaderNodeVectorMath', operation=op); nt.links.new(a, n.inputs[0]); n.inputs[1].default_value = b_; return n.outputs[0]
sky = vm('MULTIPLY', vm('MINIMUM', env.outputs[0], (1.1, .95, .9)), (.50, .78, 1.40))   # clip the sun, cool it down
sep = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(tc.outputs['Generated'], sep.inputs[0])
msk = ramp(nt, sep.outputs[2], [(0, 0.), (.02, 1.)]); mx = node(nt, 'ShaderNodeMix', data_type='RGBA')
nt.links.new(msk, mx.inputs[0]); mx.inputs[6].default_value = (.20, .29, .46, 1); nt.links.new(sky, mx.inputs[7])
nt.links.new(mx.outputs[2], bg.inputs[0]); bg.inputs[1].default_value = .62

# -------------------------------------------------------------------- render
sc.render.engine = 'CYCLES'; c = sc.cycles
if A.gpu:
    pf = bpy.context.preferences.addons['cycles'].preferences; pf.compute_device_type = A.gpu; pf.get_devices()
    for d in pf.devices: d.use = True
    c.device = 'GPU'
sc.render.resolution_x, sc.render.resolution_y = map(int, A.res.split('x')); sc.render.resolution_percentage = 100
c.samples = A.spp; c.use_adaptive_sampling = True; c.adaptive_threshold = .04
c.use_denoising = True; c.denoiser = 'OPENIMAGEDENOISE'; c.denoising_prefilter = 'ACCURATE'
c.max_bounces = 7; c.diffuse_bounces = 2; c.glossy_bounces = 3; c.transmission_bounces = 6; c.transparent_max_bounces = 8
c.caustics_reflective = False; c.caustics_refractive = False; c.sample_clamp_indirect = 6; c.sample_clamp_direct = 60; c.blur_glossy = .5
sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = .5
sc.render.use_persistent_data = True
sc.view_settings.view_transform = 'AgX'
im = sc.render.image_settings; im.file_format = 'OPEN_EXR'; im.color_depth = '16'; im.color_mode = 'RGB'
if A.save_blend: bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(A.save_blend), compress=True)
os.makedirs(A.out, exist_ok=True)
import time
for f in range(A.start, A.end + 1, A.step):
    p = os.path.abspath(f'{A.out}/{f:04d}.exr')
    if os.path.exists(p): continue
    t0 = time.time(); sc.frame_set(f); sc.render.filepath = p; bpy.ops.render.render(write_still=True)
    print(f'FRAME {f} {time.time()-t0:.1f}s', flush=True)
