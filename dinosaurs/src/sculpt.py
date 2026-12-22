"""Tiny implicit-surface sculpting kit.

Everything is authored in REAL-WORLD METRES (x = tailward, z = up, y = lateral,
animal's left at -y), then meshed at print scale. Shapes are blended
signed-distance-like fields, so the result is always one closed solid.
"""
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from numba import njit
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from skimage.measure import marching_cubes


@njit(cache=True, nogil=True, fastmath=True)
def _tube(P, C, T, N, B, R, cap0, cap1, xonly, out):
    """Generalised cylinder. R columns: r(+N), r(-N), r(side), superellipse exponent."""
    m = C.shape[0]
    for i in range(P.shape[0]):
        px, py, pz = P[i]
        best = 1e30
        bj = 0
        for j in range(m):
            d = (px-C[j, 0])**2
            if not xonly:
                d += (py-C[j, 1])**2 + (pz-C[j, 2])**2
            if d < best:
                best = d
                bj = j
        t = (px-C[bj, 0])*T[bj, 0] + (py-C[bj, 1])*T[bj, 1] + (pz-C[bj, 2])*T[bj, 2]
        k = bj+1 if t > 0 else bj-1
        over = 0.0
        w = 0.0
        if k < 0 or k >= m:
            k = bj
            over = abs(t)
        else:
            seg = abs(C[k, 0]-C[bj, 0]) if xonly else np.sqrt((C[k, 0]-C[bj, 0])**2+(C[k, 1]-C[bj, 1])**2+(C[k, 2]-C[bj, 2])**2)
            w = min(abs(t)/max(seg, 1e-9), 1.0)
        u = 1-w
        dx = px-(u*C[bj, 0]+w*C[k, 0])
        dy = py-(u*C[bj, 1]+w*C[k, 1])
        dz = pz-(u*C[bj, 2]+w*C[k, 2])
        n = dx*(u*N[bj, 0]+w*N[k, 0])+dy*(u*N[bj, 1]+w*N[k, 1])+dz*(u*N[bj, 2]+w*N[k, 2])
        b = dx*(u*B[bj, 0]+w*B[k, 0])+dy*(u*B[bj, 1]+w*B[k, 1])+dz*(u*B[bj, 2]+w*B[k, 2])
        ra = u*R[bj, 0]+w*R[k, 0]
        rb = u*R[bj, 1]+w*R[k, 1]
        rs = u*R[bj, 2]+w*R[k, 2]
        e = u*R[bj, 3]+w*R[k, 3]
        rn = ra if n > 0 else rb
        q = (abs(n/rn)**e + abs(b/rs)**e)**(1/e)
        ln = np.sqrt(n*n+b*b)
        rr = ln/q if q > 1e-6 else min(rn, rs)
        if over > 0:
            c = cap0 if bj == 0 else cap1
            q2 = np.sqrt(q*q+(over/(c*min(rn, rs)))**2)
            out[i] = (q2-1)*min(rr, 1.6*min(rn, rs))
        else:
            out[i] = (q-1)*min(rr, 1.6*min(rn, rs))


class Tube:
    """st rows: x, y, z, r_dorsal/front, r_ventral/back, r_side[, exponent]"""

    def __init__(self, st, n=None, side=(0, 1, 0), cap=(1, 1), e=2.0, xonly=False):
        st = [list(s)+[e]*(7-len(s)) for s in st]
        a = np.array(st, float)
        L = np.r_[0, np.cumsum(np.maximum(np.linalg.norm(np.diff(a[:, :3], axis=0), axis=1), 1e-6))]
        n = n or max(24, 14*len(a))
        s = np.linspace(0, L[-1], n)
        if len(a) > 2:
            v = PchipInterpolator(L, a)(s)
            # smooth the centreline a little so joints bend rather than kink
            c = v[:, :3].copy()
            for _ in range(max(2, n//30)):
                c[1:-1] = (c[:-2]+2*c[1:-1]+c[2:])/4
            v[:, :3] = c
        else:
            v = np.array([np.interp(s, L, a[:, i]) for i in range(7)]).T
        self.C = v[:, :3].copy()
        T = np.gradient(self.C, axis=0)
        T /= np.linalg.norm(T, axis=1)[:, None]
        B = np.tile(np.array(side, float), (n, 1))
        B -= (B*T).sum(1)[:, None]*T
        B /= np.linalg.norm(B, axis=1)[:, None]
        N = np.cross(T, B)
        # +N is 'front' (headward) on upright limbs and 'up' on lengthwise forms
        run = np.abs(self.C[-1]-self.C[0])
        ref = np.array([-1., 0, 0]) if run[2] > run[0]*.8 else np.array([0, 0, 1.])
        if N[0] @ ref < 0:
            N *= -1
        # keep one consistent side along the tube
        for i in range(1, n):
            if N[i] @ N[i-1] < 0:
                N[i] *= -1
        if xonly:   # sections stay vertical: no medial-axis seams on long horizontal forms
            T[:], N[:], B[:] = (1, 0, 0), (0, 0, 1), (0, 1, 0)
        self.xonly = xonly
        self.T, self.N, self.B, self.R, self.cap = T, N, B, v[:, 3:].copy(), cap
        r = self.R[:, :3].max(1)[:, None]*1.1
        self.lo, self.hi = (self.C-r).min(0), (self.C+r).max(0)

    def __call__(self, P):
        out = np.empty(len(P))
        _tube(P, self.C, self.T, self.N, self.B, self.R, *map(float, self.cap), self.xonly, out)
        return out


class Ell:
    """Ellipsoid; pitch rotates in the x-z plane (deg), yaw about z, roll about x."""

    def __init__(self, c, r, pitch=0, yaw=0, roll=0):
        self.c, self.r = np.array(c, float), np.array(r, float)
        p, w, o = np.radians([pitch, yaw, roll])
        Ry = np.array([[np.cos(p), 0, -np.sin(p)], [0, 1, 0], [np.sin(p), 0, np.cos(p)]])
        Rz = np.array([[np.cos(w), -np.sin(w), 0], [np.sin(w), np.cos(w), 0], [0, 0, 1]])
        Rx = np.array([[1, 0, 0], [0, np.cos(o), -np.sin(o)], [0, np.sin(o), np.cos(o)]])
        self.M = Rz@Ry@Rx
        h = np.sqrt(((self.M*self.r)**2).sum(1))
        self.lo, self.hi = self.c-h, self.c+h

    def __call__(self, P):
        q = (P-self.c)@self.M
        k0 = np.linalg.norm(q/self.r, axis=1)
        k1 = np.linalg.norm(q/self.r**2, axis=1)
        return k0*(k0-1)/np.maximum(k1, 1e-9)


def closed_spline(pts, n=500):
    """Centripetal Catmull-Rom through a closed outline."""
    p = np.array(pts, float)
    m = len(p)
    out = []
    for i in range(m):
        a, b, c, d = p[i-1], p[i], p[(i+1) % m], p[(i+2) % m]
        t1 = np.linalg.norm(b-a)**.5+1e-9
        t2 = t1+np.linalg.norm(c-b)**.5+1e-9
        t3 = t2+np.linalg.norm(d-c)**.5+1e-9
        t = np.linspace(t1, t2, max(4, n//m), endpoint=False)[:, None]
        A1 = (t1-t)/t1*a+t/t1*b
        A2 = (t2-t)/(t2-t1)*b+(t-t1)/(t2-t1)*c
        A3 = (t3-t)/(t3-t2)*c+(t-t2)/(t3-t2)*d
        B1 = (t2-t)/t2*A1+t/t2*A2
        B2 = (t3-t)/(t3-t1)*A2+(t-t1)/(t3-t1)*A3
        out.append((t2-t)/(t2-t1)*B1+(t-t1)/(t2-t1)*B2)
    return np.vstack(out)


class Profile:
    """Solid from an exact side-view outline (x,z) plus half-width control points
    (x, z, halfwidth). `round_` is the edge-rounding depth."""

    def __init__(self, outline, widths, round_, e=2.2, y0=0.0, res=700, sigma=None):
        from matplotlib.path import Path
        from scipy.ndimage import distance_transform_edt as edt
        from scipy.interpolate import RBFInterpolator
        o = closed_spline(outline)
        pad = round_*1.5
        self.lo2, hi2 = o.min(0)-pad, o.max(0)+pad
        self.h = (hi2-self.lo2).max()/res
        nx, nz = np.ceil((hi2-self.lo2)/self.h).astype(int)+1
        X, Z = np.meshgrid(self.lo2[0]+np.arange(nx)*self.h, self.lo2[1]+np.arange(nz)*self.h, indexing='ij')
        G = np.c_[X.ravel(), Z.ravel()]
        ins = Path(o).contains_points(G).reshape(nx, nz)
        from scipy.ndimage import gaussian_filter
        self.d = gaussian_filter((edt(ins)-edt(~ins))*self.h, 1.0)
        w = np.array(widths, float)
        cs = 8
        Wc = RBFInterpolator(w[:, :2], w[:, 2], kernel='linear', smoothing=0)(np.c_[X[::cs, ::cs].ravel(), Z[::cs, ::cs].ravel()])
        from scipy.ndimage import zoom
        Wc = gaussian_filter(Wc.reshape(X[::cs, ::cs].shape), 2.0)
        self.W = np.clip(zoom(Wc, (nx/Wc.shape[0], nz/Wc.shape[1]), order=1), w[:, 2].min()*.8, None)
        self.rd, self.e, self.y0 = round_, e, y0
        wm = w[:, 2].max()*1.1
        self.lo = np.array([self.lo2[0], y0-wm, self.lo2[1]])
        self.hi = np.array([hi2[0], y0+wm, hi2[1]])

    def __call__(self, P):
        from scipy.ndimage import map_coordinates as mc
        ij = np.c_[(P[:, 0]-self.lo2[0])/self.h, (P[:, 2]-self.lo2[1])/self.h].T
        d = mc(self.d, ij, order=1, mode='nearest')
        W = mc(self.W, ij, order=1, mode='nearest')
        s = np.array(self.d.shape)[:, None]-1
        ex = np.linalg.norm((ij-np.clip(ij, 0, s))*self.h, axis=0)
        d = d-ex
        a = np.maximum(1-d/self.rd, 0)
        q = (a**self.e+np.abs((P[:, 1]-self.y0)/W)**self.e)**(1/self.e)
        return (q-1)*np.minimum(self.rd, W)


def smin(a, b, k):
    if np.ndim(k) == 0 and k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k-np.abs(a-b), 0)/k
    return np.minimum(a, b)-h*h*k*.25


class Model:
    def __init__(self):
        self.ops = []
        self.tags = {}

    def add(self, prim, k=.03):
        self.ops.append(('+', prim, k))
        return self

    def tag(self, name, prim, k=.01):
        """add, and remember the part so skin texture / colour can treat it differently"""
        self.tags.setdefault(name, []).append(prim)
        return self.add(prim, k)

    def tagged(self, name, P):
        d = np.full(len(P), 9.0)
        for p in self.tags.get(name, []):
            i = np.where(((P > p.lo-.05) & (P < p.hi+.05)).all(1))[0]
            if len(i):
                d[i] = np.minimum(d[i], p(P[i]))
        return d

    def cut(self, prim, k=.01):
        self.ops.append(('-', prim, k))
        return self

    def groove(self, prim, depth, width):
        """engrave a soft crease where `prim`'s surface meets the body"""
        self.ops.append(('g', prim, (depth, width)))
        return self

    def both(self, f, k=.03, op='add'):
        for s in (-1, 1):
            getattr(self, op)(f(s), k)
        return self

    def __call__(self, P, margin=0.0):
        lo, hi = P.min(0), P.max(0)
        f = np.full(len(P), 1.0)
        for op, p, k in self.ops:
            kk = k[1]*3 if op == 'g' else (.3 if callable(k) else k)
            if np.any(p.lo-kk-margin > hi) or np.any(p.hi+kk+margin < lo):
                continue
            d = p(P)
            if callable(k):
                k = k(P)
            if op == '+':
                f = smin(f, d, k)
            elif op == '-':
                f = -smin(-f, d, k)
            else:
                f = f+k[0]*np.exp(-(d/k[1])**2)
        return f

    def bounds(self):
        A = [o for o in self.ops if o[0] == '+']
        return np.min([o[1].lo for o in A], 0), np.max([o[1].hi for o in A], 0)

    def mesh(self, h, zmin=None, block=40, threads=4, crop=None):
        """h: voxel size in metres. Returns (V, F). Only blocks near the surface are refined."""
        lo, hi = self.bounds() if crop is None else map(np.array, crop)
        lo, hi = lo-4*h, hi+4*h
        n = np.ceil((hi-lo)/h).astype(int)+1
        nb = np.ceil(n/block).astype(int)
        n = nb*block+1
        vol = np.full(n, 1.0, np.float32)
        jobs = [(i, j, k) for i in range(nb[0]) for j in range(nb[1]) for k in range(nb[2])]
        bh = block*h

        def run(b):
            b = np.array(b)
            o = lo+b*bh
            c = np.stack(np.meshgrid(*[np.linspace(0, bh, 6)]*3, indexing='ij'), -1).reshape(-1, 3)+o
            fc = self(c, margin=bh)
            sl = tuple(slice(i*block, i*block+block+1) for i in b)
            if fc.min() > bh*.45:
                return
            if fc.max() < -bh*.45:
                vol[sl] = -1
                return
            g = np.stack(np.meshgrid(*[o[a]+np.arange(block+1)*h for a in range(3)], indexing='ij'), -1).reshape(-1, 3)
            f = self(g, margin=bh)
            if zmin is not None:
                f = np.maximum(f, zmin-g[:, 2])
            vol[sl] = f.reshape((block+1,)*3)
        with ThreadPoolExecutor(threads) as ex:
            list(ex.map(run, jobs))
        self.vol, self.vlo, self.vh = vol, lo, h
        V, F, _, _ = marching_cubes(vol, 0.0, spacing=(h,)*3)
        return V+lo, F.astype(np.int64)


# ---------- surface detail ----------
def vnormals(V, F):
    fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]])
    N = np.zeros_like(V)
    for i in range(3):
        for a in range(3):
            N[:, a] += np.bincount(F[:, i], fn[:, a], len(V))
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-20)[:, None]
    # marching cubes leaves sliver triangles; relax normals so displacement can't spike
    for _ in range(3):
        S = N.copy()
        for i, j in ((0, 1), (1, 2), (2, 0)):
            for a in range(3):
                S[:, a] += np.bincount(F[:, i], N[F[:, j], a], len(V))
        N = S/np.maximum(np.linalg.norm(S, axis=1), 1e-20)[:, None]
    return N


def poisson(V, size, seed=0):
    """Variable-radius dart throwing on mesh vertices; size = per-vertex scale diameter."""
    rng = np.random.default_rng(seed)
    dens = 1/size**2
    n = int(min(len(V), 14*(dens.sum()/len(V))*len(V)*_vert_area(V)))
    idx = rng.choice(len(V), max(n, 10), p=dens/dens.sum(), replace=n > len(V))
    idx = np.unique(idx)
    rng.shuffle(idx)
    return idx[_dart(V[idx], size[idx]*.82, float(size.max()))]


def _vert_area(V):
    s = V[np.random.default_rng(1).choice(len(V), 2000)]
    d = cKDTree(V).query(s, 2)[0][:, 1]
    return np.median(d)**2


@njit(cache=True)
def _dart(P, r, rmax):
    lo = np.array([P[:, 0].min(), P[:, 1].min(), P[:, 2].min()])
    G = ((P-lo)/rmax).astype(np.int64)
    M = 2*len(P)+1
    head = np.full(M, -1, np.int64)
    nxt = np.full(len(P), -1, np.int64)
    keep = np.zeros(len(P), np.bool_)
    for i in range(len(P)):
        ok = True
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    j = head[((G[i, 0]+a)*73856093+(G[i, 1]+b)*19349663+(G[i, 2]+c)*83492791) % M]
                    while j >= 0 and ok:
                        d = (P[i, 0]-P[j, 0])**2+(P[i, 1]-P[j, 1])**2+(P[i, 2]-P[j, 2])**2
                        if d < min(r[i], r[j])**2:
                            ok = False
                        j = nxt[j]
                    if not ok:
                        break
                if not ok:
                    break
            if not ok:
                break
        if ok:
            keep[i] = True
            key = (G[i, 0]*73856093+G[i, 1]*19349663+G[i, 2]*83492791) % M
            nxt[i] = head[key]
            head[key] = i
    return keep


def pebbles(V, idx, size):
    """Height 0..1 of a non-overlapping polygonal tubercle mosaic (Voronoi cells)."""
    d, j = cKDTree(V[idx]).query(V, 2, workers=-1)
    s = size[idx][j[:, 0]]
    e = np.clip((d[:, 1]-d[:, 0])/(s*.55), 0, 1)
    return e*(2-e), idx[j[:, 0]]


def noise(P, freq, seed=0, octaves=3):
    """cheap smooth value noise, roughly -1..1"""
    out = np.zeros(len(P))
    amp = tot = 0
    for o in range(octaves):
        out += _vn(P*freq*2**o, seed+o)*.5**o
        tot += .5**o
    return out/tot


@njit(cache=True, fastmath=True)
def _vn(P, seed):
    r = np.empty(len(P))
    for i in range(len(P)):
        f0 = np.floor(P[i])
        t = P[i]-f0
        t = t*t*(3-2*t)
        a = 0.0
        for c in range(8):
            o0, o1, o2 = c & 1, c >> 1 & 1, c >> 2 & 1
            h = np.sin((f0[0]+o0)*127.1+(f0[1]+o1)*311.7+(f0[2]+o2)*74.7+seed*53.3)*43758.5453
            h = h-np.floor(h)
            a += h*(t[0] if o0 else 1-t[0])*(t[1] if o1 else 1-t[1])*(t[2] if o2 else 1-t[2])
        r[i] = a*2-1
    return r


def spots(P, spacing, r, seed=0, jitter=.45):
    """hand-painted looking spots: anisotropic soft ellipses on a jittered 3-D scatter. r = (rx, ry, rz)"""
    rng = np.random.default_rng(seed)
    r = np.array(r)
    sp = np.array(spacing)
    lo = np.floor(P.min(0)/sp)-1
    n = (np.ceil(P.max(0)/sp)+2-lo).astype(int)
    g = np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing='ij'), -1).reshape(-1, 3).astype(float)
    g[:, 0] += .5*(g[:, 2] % 2)
    c = (g+lo+rng.uniform(-jitter, jitter, g.shape))*sp
    sc = rng.uniform(.55, 1.15, len(c))
    d, j = cKDTree(c/r).query(P/r, 3, workers=-1)
    return np.max(1-d/sc[j], axis=1)          # >0 inside a spot


def relax(V, F, it=4, lam=.5):
    """slide vertices along the surface to even out sliver triangles; shape is untouched"""
    deg = np.bincount(F.ravel(), minlength=len(V))[:, None]*2.
    for _ in range(it):
        S = np.zeros_like(V)
        for i, j in ((0, 1), (1, 2), (2, 0)):
            for a in range(3):
                S[:, a] += np.bincount(F[:, i], V[F[:, j], a], len(V))+np.bincount(F[:, j], V[F[:, i], a], len(V))
        d = S/deg-V
        N = vnormals(V, F)
        V = V+lam*(d-(d*N).sum(1)[:, None]*N)
    return V
