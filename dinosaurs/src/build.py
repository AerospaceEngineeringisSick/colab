"""python build.py [hypacrosaurus|camptosaurus|camptosaurus_scaly|all] [--voxel 0.25] [--preview DIR]
Writes print-ready STLs (mm, Z up) to ../models. Full-detail painted meshes go to the temp folder for refs.py."""
import sys, os, time, json, argparse
import numpy as np
import trimesh
from scipy import ndimage as ndi
import animals, skin
from sculpt import noise, relax

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'models')
JOBS = {
    'hypacrosaurus': dict(fn=animals.hypacrosaurus, skin=skin.hypacrosaurus, scale=30, label=('HYPACROSAURUS ALTISPINUS', 'CRETACEOUS · ALBERTA · 1:30')),
    'camptosaurus': dict(fn=animals.camptosaurus, skin=skin.camptosaurus, scale=20, label=('CAMPTOSAURUS DISPAR', 'JURASSIC · WYOMING · 1:20')),
    'camptosaurus_scaly': dict(fn=lambda: animals.camptosaurus(False), skin=skin.camptosaurus, scale=20, label=None)}

FDM = {'hypacrosaurus': 48, 'camptosaurus': 32, 'camptosaurus_scaly': 32}


def largest(V, F):
    t = trimesh.Trimesh(V, F, process=False)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    e = t.edges
    n, lab = connected_components(coo_matrix((np.ones(len(e), bool), (e[:, 0], e[:, 1])), shape=(len(V),)*2), directed=False)
    keep = lab == np.bincount(lab).argmax()
    new = np.cumsum(keep)-1
    return V[keep], new[F[keep[F[:, 0]]]], n


def figure(job, vox, detail=True, crop=None, threads=4, fdm=False):
    mm = job['scale']/1000                       # one print-mm in life-size metres
    m = job['fn']()
    V, F = m.mesh(vox*mm, zmin=0, threads=threads, crop=crop)
    if crop is None:
        V, F, n = largest(V, F)
    z0 = V[:, 2] < .02*mm
    V = relax(V, F)
    V[z0, 2] = 0
    m.F = F
    h, N, C = job['skin'](V, m, mm, detail)
    sole = V[:, 2] < .25*mm
    if fdm:                                      # 0.4 mm nozzle: deeper scales, sturdier claws and fingers
        h = h*1.4+.22*mm*np.clip(2-m.tagged('claw', V)/(.35*mm), 0, 1)
        for k in ('foreL', 'foreR'):
            if len(m.pose[k]) == 3:              # Camptosaurus' free hands
                h += .18*mm*np.clip(2-np.linalg.norm(V-m.pose[k][2]-[-.05, 0, -.08], axis=1)/.085, 0, 1)
    V2 = V+N*(h*~sole)[:, None]
    V2[:, 2] = np.maximum(V2[:, 2], 0)
    return V2/mm, F, C, m


def base(job, V, F, vox=.2, fused=False):
    """oval forest-floor plinth: press-fit sockets under each foot, raised name"""
    from PIL import Image, ImageDraw, ImageFont
    import matplotlib
    font = os.path.join(os.path.dirname(matplotlib.__file__), 'mpl-data/fonts/ttf/DejaVuSans-Bold.ttf')
    T, sink, clr = (3.6, .5, 0) if fused else (6.0, 1.6, .18)
    feet = V[V[:, 2] < sink+.1]
    lo, hi = feet.min(0), feet.max(0)
    c = (lo+hi)/2
    ax = (hi[0]-lo[0])/2+15
    front = lo[1]-(12.0 if fused else 16.0)                           # room for lettering on the viewer (left) side
    y0, y1 = front, hi[1]+9
    cy, ay = (y0+y1)/2, (y1-y0)/2+3
    xs = np.arange(c[0]-ax-1, c[0]+ax+1, vox)
    ys = np.arange(cy-ay-1, cy+ay+1, vox)
    X, Y = np.meshgrid(xs, ys, indexing='ij')
    P = np.c_[X.ravel(), Y.ravel(), np.zeros(X.size)]
    e = 3.2
    r = (np.abs((X-c[0])/ax)**e+np.abs((Y-cy)/ay)**e)**(1/e)
    edge = (1-r)*min(ax, ay)                     # ~mm inside the outline
    H = T+(.75*noise(P, .06, 3)+.42*noise(P, .22, 4)+.20*noise(P, .8, 5)).reshape(X.shape)
    rng = np.random.default_rng(5)
    strip = skin.ss(lo[1]-3.2, lo[1]-5.2, Y)     # smooth name panel
    H = H*(1-strip)+(T-.4)*strip
    # leaf litter, conifer needles and pebbles, away from the lettering
    for _ in range(170):
        px, py = rng.uniform(c[0]-ax, c[0]+ax), rng.uniform(lo[1]-2.5, y1)
        a = rng.uniform(0, np.pi)
        u, w = (X-px)*np.cos(a)+(Y-py)*np.sin(a), -(X-px)*np.sin(a)+(Y-py)*np.cos(a)
        if rng.random() < .55:
            H += .45*np.exp(-(u/rng.uniform(1.6, 3.2))**4-(w/.42)**2)*(1-strip)
        else:
            s = rng.uniform(.6, 1.5)
            H += .55*s*np.sqrt(np.clip(1-(u/s)**2-(w/(s*.75))**2, 0, 1))*(1-strip)
    H = np.minimum(H, T-1.2+2.6*np.sqrt(np.clip(edge, 0, 4)/4))
    # sockets: every column the feet occupy in their lowest 1.6 mm, plus clearance
    occ = np.zeros(X.shape, bool)
    pts = feet[:, :2]
    tri = V[F[(V[F][:, :, 2] < sink+.1).all(1)]]
    for q in (pts, tri.mean(1)[:, :2]):
        i = np.clip(((q-[xs[0], ys[0]])/vox).round().astype(int), 0, np.array(X.shape)-1)
        occ[i[:, 0], i[:, 1]] = True
    occ = ndi.binary_fill_holes(ndi.binary_closing(occ, iterations=2))
    d = ndi.distance_transform_edt(~occ)*vox
    if fused:                                    # level ground right round each foot so no toe is buried
        w = skin.ss(3.0, .8, d)
        H = H*(1-w)+T*w
    H = H if fused else np.where(d <= clr+vox*.5, T-sink, np.where(d < 2.2, np.minimum(H, T+.5*np.exp(-((d-1.1)/.6)**2)), H))
    # lettering
    S = 8
    big, small = job['label']
    small = '' if fused else small               # too fine for a 0.4 mm nozzle
    im = Image.new('L', (int((xs[-1]-xs[0])*S), int((ys[-1]-ys[0])*S)))
    dr = ImageDraw.Draw(im)
    width = 2*ax*.80
    fs = 60
    fs = min(int(fs*width*S/dr.textlength(big, ImageFont.truetype(font, fs))), int(5.0*S))
    f1 = ImageFont.truetype(font, fs)
    f2 = ImageFont.truetype(font, min(int(fs*.8), int(60*width*S/max(1, dr.textlength(small, ImageFont.truetype(font, 60))))))
    ycap = lo[1]-5.6
    top = (ys[-1]-ycap)*S
    cx = im.width/2
    dr.text((cx, top), big, 255, f1, anchor='mt')
    dr.text((cx, top+fs*1.08), small, 255, f2, anchor='mt')
    t = np.array(im)[::-1].T/255.
    ti = ndi.map_coordinates(ndi.gaussian_filter(t, S*.05), [(X-xs[0])*S, (Y-ys[0])*S], order=1)
    H = H+.8*skin.ss(.3, .7, ti)*strip
    zs = np.arange(-2*vox, T+4, vox)
    f = np.minimum(np.minimum(H[:, :, None]-zs, zs), np.minimum(edge+.35*np.minimum(zs-.0, 0), 9)[:, :, None] if np.ndim(edge+zs[0]) == 0 else edge[:, :, None])
    f = np.pad(f, 1, constant_values=-1)
    from skimage.measure import marching_cubes
    v, g, _, _ = marching_cubes(f.astype(np.float32), 0, spacing=(vox,)*3)
    v = v-vox+[xs[0], ys[0], zs[0]]
    v, g, _ = largest(v, g)
    m = trimesh.Trimesh(v, g, process=False)
    if m.volume < 0:
        g = g[:, ::-1]
    return v, g


def report(V, F):
    t = trimesh.Trimesh(V, F, process=False)
    cnt = edges(V, F)[1]
    d = dict(triangles=len(F), watertight=bool((cnt == 2).all()), winding_ok=bool(t.is_winding_consistent), volume_cm3=round(float(t.volume)/1000, 2),
             size_mm=[round(float(a), 1) for a in np.ptp(V, axis=0)])
    d['centre_of_mass_mm'] = [round(float(a), 1) for a in t.center_mass]
    return d


def edges(V, F):
    e = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]])
    s = np.sort(e, 1).astype(np.int64)
    _, inv, cnt = np.unique(s[:, 0]*len(V)+s[:, 1], return_inverse=True, return_counts=True)
    return e, cnt[inv]


def unpinch(V, F):
    """Simplification can fold a scale crevice shut so one edge is shared by four faces.
    Cut out the few triangles round such an edge and re-cap the hole."""
    for _ in range(5):
        e, c = edges(V, F)
        if (c == 2).all():
            break
        F = F[~np.isin(F, e[c != 2]).any(1)]
        e, c = edges(V, F)
        nxt = {}
        for a, b in e[c == 1]:
            nxt.setdefault(int(b), []).append(int(a))       # reversed: the cap must run against the rim
        caps, extra = [], []
        while nxt:
            a = start = next(iter(nxt))
            loop = []
            while True:
                loop.append(a)
                b = nxt[a].pop()
                if not nxt[a]:
                    del nxt[a]
                a = b
                if a == start:
                    break
            k = len(V)+len(extra)
            extra.append(V[loop].mean(0))
            caps += [(p, q, k) for p, q in zip(loop, loop[1:]+loop[:1])]
        V, F = np.vstack([V, extra]), np.vstack([F, caps])
    used = np.unique(F)
    new = np.zeros(len(V), np.int64)
    new[used] = np.arange(len(used))
    return V[used], new[F]


def simplify(V, F, n):
    if n >= len(F):
        return V, F
    import fast_simplification
    v, f = fast_simplification.simplify(V.astype(np.float32), F.astype(np.int32), target_count=n)
    return unpinch(v.astype(float), f.astype(np.int64))


def run(name, vox, tris):
    job = JOBS[name]
    t0 = time.time()
    V, F, C, m = figure(job, vox)
    off = np.array([(V[:, 0].min()+V[:, 0].max())/2, 0, 0])
    os.makedirs(OUT, exist_ok=True)
    s, sf = simplify(V-off, F, min(tris, len(F)))
    rep = {'scale': f"1:{job['scale']}", 'hip_x_mm': round(float(-off[0]), 2), 'figure': report(s, sf)}
    trimesh.Trimesh(s, sf, process=False).export(f'{OUT}/{name}_1-{job["scale"]}.stl')
    np.savez(f'/tmp/{name}_full.npz', V=(V-off).astype(np.float32), F=F.astype(np.int32), C=C.astype(np.float32))
    if job['label']:
        bv, bf = base(job, V, F)
        bs, bsf = simplify(bv-off, bf, 260000)
        rep['base'] = report(bs, bsf)
        trimesh.Trimesh(bs, bsf, process=False).export(f'{OUT}/{name}_base_1-{job["scale"]}.stl')
        np.savez_compressed(f'/tmp/{name}_base.npz', V=bs.astype(np.float32), F=bsf.astype(np.int32))
    print(name, json.dumps(rep), round(time.time()-t0), 's', flush=True)
    return rep


def run_fdm(name, vox, tris):
    """one solid piece, animal fused to its base, for a 0.4 mm nozzle"""
    import manifold3d as mf
    job = dict(JOBS[name], scale=FDM[name])
    V, F, C, m = figure(job, vox, fdm=True)
    off = np.array([(V[:, 0].min()+V[:, 0].max())/2, 0, 0])
    bv, bf = base(job, V, F, fused=True)
    solid = lambda v, f: mf.Manifold(mf.Mesh64(v.astype(np.float64), f.astype(np.uint64)))
    A, B = solid(V-off+[0, 0, 3.6-.5], F), solid(bv-off, bf)
    assert A.status() == B.status() == mf.Error.NoError, (A.status(), B.status())
    g = (A+B).to_mesh64()
    v, f = simplify(np.array(g.vert_properties)[:, :3], np.array(g.tri_verts).astype(np.int64), tris)
    v, f, _ = largest(v, f)
    rep = {'scale': f"1:{job['scale']}", 'one_piece': report(v, f)}
    trimesh.Trimesh(v, f, process=False).export(f'{OUT}/{name}_A1_one_piece_1-{job["scale"]}.stl')
    print(name, json.dumps(rep), flush=True)
    return rep


if __name__ == '__main__':
    a = argparse.ArgumentParser()
    a.add_argument('which', nargs='?', default='all')
    a.add_argument('--voxel', type=float, default=.25)
    a.add_argument('--tris', type=int, default=1600000)
    a.add_argument('--fdm', action='store_true', help='one-piece version for a 0.4 mm nozzle printer')
    a = a.parse_args()
    for n in (JOBS if a.which == 'all' else [a.which]):
        r = (run_fdm if a.fdm else run)(n, a.voxel, a.tris)
        json.dump(r, open(f"{OUT}/{n}{'_A1' if a.fdm else ''}_report.json", 'w'), indent=1)
