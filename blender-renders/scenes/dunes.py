"""Raking light on big desert dunes, one line of footprints. 1 unit = 1 m."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
from kit import *


EL, AZ = 13, -68
dusk(EL, AZ, [(0, (.80, .56, .38)), (.25, (.55, .50, .47)), (.55, (.20, .31, .48)), (1, (.06, .14, .33))], (1, .62, .32), clouds=.35, strength=.75)
sun(EL, AZ, 5.2, (1, .70, .42), 1.)
def height(x, y):
    def ridge(L, seed, amp, rot, wl):
        c, s = math.cos(rot), math.sin(rot); u = x * c + y * s; v = -x * s + y * c
        u = u + L * .55 * vnoise(u, v, seed, wl) + L * .16 * vnoise(u, v, seed + 1, wl * .33); p = np.mod(u / L, 1)
        a = np.where(p < .70, .5 - .5 * np.cos(np.pi * (p / .70) ** 1.25), np.clip(1 - (p - .70) / .30, 0, 1)); a = np.where(p >= .70, a * a * (.35 + .65 * a) ** .3, a)
        return amp * a * (.65 + .45 * vnoise(u, v, seed + 2, wl * 1.7))
    return ridge(120, 11, 17, .35, 130) + ridge(41, 21, 3.6, .10, 48) + .9 * vnoise(x, y, 31, 17) + 4 * vnoise(x, y, 32, 300)
nx, ny = 1500, 2000
yy = 1.2 * (1500 / 1.2) ** np.linspace(0, 1, ny); u = np.linspace(-1, 1, nx); Y = np.repeat(yy[:, None], nx, 1); X = u[None] * (Y * .62 + 2.0); Z = height(X, Y)
# footprints wander off toward the ridge
s = np.arange(2.2, 46, .36); px = .55 + .035 * s + 1.0 * np.sin(s * .11) ; py = s
for i, (x0, y0) in enumerate(zip(px, py)):
    hd = math.atan2(np.gradient(px, s)[i], 1); x0 += (.10 if i % 2 else -.10); j0, j1 = np.searchsorted(yy, [y0 - .5, y0 + .5]); a, b_ = X[j0:j1] - x0, Y[j0:j1] - y0
    p, q = a * math.cos(hd) - b_ * math.sin(hd), a * math.sin(hd) + b_ * math.cos(hd); wd = .050 * (1 + .22 * np.tanh(q / .05)) * (1 - .16 * np.exp(-((q + .02) / .04) ** 2)); d = np.sqrt((p / wd) ** 2 + (q / .135) ** 2) + .10 * vnoise(X[j0:j1] * 40, Y[j0:j1] * 40, 77, 1.)
    Z[j0:j1] += -.024 * (1 + .35 * np.tanh(q / .06)) / (1 + np.exp((d - 1) * 4.5)) + .010 * np.exp(-((d - 1.5) / .34) ** 2)
m, nt, b = mat('sand'); b.inputs['Roughness'].default_value = .93; b.inputs['Specular IOR Level'].default_value = .2
nt.links.new(ramp(nt, noise(nt, .06, 8, .6), [(.3, (.46, .235, .10)), (.7, (.60, .345, .165))]), b.inputs['Base Color'])
tc = node(nt, 'ShaderNodeTexCoord'); mp = node(nt, 'ShaderNodeMapping'); mp.inputs['Rotation'].default_value = (0, 0, .5); nt.links.new(tc.outputs['Object'], mp.inputs[0])
wv = node(nt, 'ShaderNodeTexWave', wave_type='BANDS', bands_direction='X', wave_profile='SIN'); nt.links.new(mp.outputs[0], wv.inputs[0])
for k, v in (('Scale', 2.6), ('Distortion', 8.5), ('Detail', 3), ('Detail Scale', .55), ('Detail Roughness', .55)): wv.inputs[k].default_value = v
cd = node(nt, 'ShaderNodeCameraData'); fade = fmath(nt, 'DIVIDE', 9., fmath(nt, 'ADD', cd.outputs['View Distance'], 9.))
g = node(nt, 'ShaderNodeNewGeometry'); sz = node(nt, 'ShaderNodeSeparateXYZ'); nt.links.new(g.outputs['True Normal'], sz.inputs[0]); flat = ramp(nt, sz.outputs[2], [(.83, 0.), (.93, 1.)])
p1 = bump(nt, b, wv.outputs[1], .8, .0125); n1 = next(n for n in nt.nodes if n.type == 'BUMP'); nt.links.new(fmath(nt, 'MULTIPLY', fade, flat), n1.inputs['Strength'])
bump(nt, b, noise(nt, 420, 2, .7), .30, .0016, p1)
idx = np.arange(nx * ny).reshape(ny, nx); F = np.stack([idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]], -1).reshape(-1, 4)
mesh_obj('desert', np.stack([X, Y, Z], -1).reshape(-1, 3), F, m)
cam = camera(32, 8); H0 = float(height(np.array([[0.]]), np.array([[.0]]))[0, 0]); far = float(height(np.array([[4.]]), np.array([[60.]]))[0, 0])
for f in range(-1, N + 3):
    e = f / N; shoot(cam, f, (-.25 + .5 * e, -1.4 + 1.3 * e, H0 + 1.75 + .25 * e), (3.2, 40, H0 + 1.75 - 3.0 + .25 * (far - H0)), (1, 9, H0), .012)
go(expo=.0, bounces=(4, 3, 1, 1))
