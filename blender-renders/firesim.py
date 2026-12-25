"""Small combustion solver -> OpenVDB sequence.

Semi-Lagrangian / MacCormack advection, burning fuel with gas expansion, buoyancy, vorticity
confinement, and an exact spectral pressure solve (mirrored in z, so the ground is a wall).
Written because Blender 5.3.1's Python build ships a Mantaflow whose LevelsetGrid lost its base class.
"""
import glob, math, os, sys, time
import numpy as np
import scipy.fft as sf
from scipy.ndimage import gaussian_filter, map_coordinates
import bpy
sys.path += [p for p in glob.glob(os.path.join(bpy.utils.resource_path('LOCAL'), 'python/lib/python*/site-packages')) if p not in sys.path]
import openvdb

def simulate(out, frames, res, size, origin, t0, seed=3, slow=.5, fps=24):
    """res cells across `size` metres in x and y, 1.1x that in z."""
    os.makedirs(out, exist_ok=True); rng = np.random.default_rng(seed)
    n = np.array([res, res, int(res * 1.1) // 2 * 2]); h = size / res; dt = slow / fps
    G = np.stack(np.meshgrid(*[np.arange(k, dtype='f4') for k in n], indexing='ij')); P = G * h + np.array(origin, 'f4')[:, None, None, None]
    kx, ky, kz = np.meshgrid(sf.fftfreq(n[0], h) * 2 * np.pi, sf.fftfreq(n[1], h) * 2 * np.pi, sf.rfftfreq(2 * n[2], h) * 2 * np.pi, indexing='ij')
    K = [k.astype('f4') for k in (kx, ky, kz)]; k2 = K[0] ** 2 + K[1] ** 2 + K[2] ** 2; k2[0, 0, 0] = 1
    U = np.zeros((3, *n), 'f4'); T, Sm, Fu = (np.zeros(n, 'f4') for _ in range(3)); damp = np.minimum.reduce([G[0], n[0] - 1 - G[0], G[1], n[1] - 1 - G[1], n[2] - 1 - G[2]]); damp = np.clip(damp / 8, 0, 1)
    even = lambda a: np.concatenate([a, a[..., ::-1]], 2); fwd = lambda a: sf.rfftn(a, workers=-1); inv = lambda a: sf.irfftn(a, s=(n[0], n[1], 2 * n[2]), workers=-1)[..., :n[2]].astype('f4')
    samp = lambda a, c: map_coordinates(a, c, order=1, mode='nearest')
    def mac(a, back, fore):
        a1 = samp(a, back); a0 = samp(a1, fore); r = a1 + .5 * (a - a0); return np.clip(np.where(abs(r - a1) > .5 * (abs(a1) + .05), a1, r), 0, None)
    def noise(sig): q = gaussian_filter(rng.normal(0, 1, n).astype('f4'), sig, mode='wrap'); return q / q.std()
    blobs = [(np.array([rng.normal(0, .62), rng.normal(.2, .5), rng.uniform(.25, 1.1)]), rng.uniform(.18, .55), t0 + int(rng.integers(0, 3)) + (5 if i % 5 == 4 else 0)) for i in range(22)]
    lump = noise(.03 * res / 1.6)
    grit = noise(.022 * res / 1.6)
    def curl(sig):
        pot = np.stack([noise(sig) for _ in range(3)]); cv = [np.gradient(pot[i], axis=j) for i, j in ((2, 1), (1, 2), (0, 2), (2, 0), (1, 0), (0, 1))]; c = np.stack([cv[0] - cv[1], cv[2] - cv[3], cv[4] - cv[5]]); return c / c.std()
    kick = curl(.028 * res); eddies = [.6 * curl(.016 * res) + .55 * curl(max(.007 * res, .9)) for _ in range(3)]
    for f in range(1, frames + 1):
        for p, r, t in blobs:
            if t <= f < t + 6:
                d = np.sqrt(((P - p[:, None, None, None].astype('f4')) ** 2).sum(0)) / r; m = np.clip((1 + .28 * lump - d) * 4, 0, 1)
                Fu = np.maximum(Fu, m * 1.25 * np.clip(.75 + .55 * grit, .05, 2)); T = np.maximum(T, m); U[2] += m * .75; U += m * kick * 2.6; q = (P - p[:, None, None, None].astype('f4')); U += m * q * 1.1
        if f >= t0:
            burn = np.minimum(Fu, 2.1 * dt * (T > .10) * (.25 + Fu)); Fu -= burn; T += burn * 3.; Sm += burn * 1.6; T -= dt * (2.4 * T ** 3 + .85 * T); np.clip(T, 0, 1.8, T); Sm *= 1 - .035 * dt * 24 * .3
            U[2] += dt * (10. * T - .35 * Sm)
            w = np.stack([np.gradient(U[2], h, axis=1) - np.gradient(U[1], h, axis=2), np.gradient(U[0], h, axis=2) - np.gradient(U[2], h, axis=0), np.gradient(U[1], h, axis=0) - np.gradient(U[0], h, axis=1)]); wm = np.sqrt((w ** 2).sum(0)); g = np.stack(np.gradient(wm, h)); g /= np.sqrt((g ** 2).sum(0)) + 1e-4
            act = np.clip(T + Sm, 0, 1); e = np.roll(eddies[f % 3], (f * 7 % res, f * 13 % res, f * 5), (1, 2, 3)); U += dt * 95. * e * np.clip(1.4 * T, 0, 1) * math.exp(-max(f - t0 - 10, 0) / 40); U += dt * 9. * h * np.cross(g, w, axis=0) * act
            U *= damp; D = fwd(even(burn / dt * 1.4)); H = [fwd(even(U[0])), fwd(even(U[1])), fwd(np.concatenate([U[2], -U[2][..., ::-1]], 2))]
            div = (K[0] * H[0] + K[1] * H[1] + K[2] * H[2]) / k2; phi = D / k2                 # curl-free part removed, expansion put back
            for i in range(3): U[i] = inv(H[i] - K[i] * div - 1j * K[i] * phi)
            U = np.clip(U, -26, 26); mid = G - .5 * dt / h * U; Um = np.stack([samp(U[i], mid) for i in range(3)]); back, fore = G - dt / h * Um, G + dt / h * Um
            T, Sm, Fu = mac(T, back, fore), mac(Sm, back, fore), mac(Fu, back, fore); U = np.stack([samp(U[i], back) for i in range(3)]); Sm *= .25 + .75 * damp
        gs = []
        for name, a in (('density', Sm), ('flame', T)):
            v = openvdb.FloatGrid(); v.copyFromArray(np.where(a < .004, 0, a).astype('f4'), tolerance=.002); v.name = name; tr = openvdb.createLinearTransform(h); tr.postTranslate(tuple(float(q) for q in origin)); v.transform = tr; v.gridClass = openvdb.GridClass.FOG_VOLUME; gs.append(v)
        openvdb.write(f'{out}/fire_{f:04d}.vdb', grids=gs)
        if f % 8 == 0: print(f'  fire sim {f}/{frames}  Tmax {T.max():.2f}  vmax {abs(U).max():.1f} m/s', flush=True)
