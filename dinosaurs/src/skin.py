"""Scales, folds and paint. V is in life-size metres; `mm` converts print mm -> metres."""
import numpy as np
from scipy.spatial import cKDTree
from sculpt import vnormals, poisson, pebbles, noise, spots


def ss(a, b, x):
    t = np.clip((x-a)/(b-a), 0, 1)
    return t*t*(3-2*t)


def groove(phase, w=.3):
    return -np.exp(-(np.sin(phase*np.pi)/w)**2)


def limbmask(V, m, rad):
    """0..1 weight of being on a leg or arm rather than on the trunk"""
    w = np.zeros(len(V))
    for k, P in m.pose.items():
        P = [np.array(p) for p in P]
        for i in range(len(P)-1):
            t, d = limb(V, P[i], P[i+1])
            rr = rad[i] if k.startswith('hind') else rad[i]*.72
            w = np.maximum(w, ss(rr*1.15, rr*.9, d)*(ss(.45, .75, t) if i == 0 else 1))
        t, d = limb(V, P[-1], P[-1]+[-.35*rad[1]/.24, 0, -.05])
        w = np.maximum(w, ss(rad[1]*1.2, rad[1], d))
    return w


def limb(V, a, b):
    """param along a->b and distance from that axis"""
    d = b-a
    t = ((V-a)@d)/(d@d)
    return t, np.linalg.norm(V-a-np.clip(t, 0, 1)[:, None]*d, axis=1)


def joint_folds(V, chains, reach, wave, width):
    """creases running round each limb, strongest on the flexor side of the joints"""
    h = np.zeros(len(V))
    w0 = noise(V, 5/reach, 5, 2)*.35
    for a, b, c in chains:
        ax = (c-a)/np.linalg.norm(c-a)
        r = np.linalg.norm(V-b, axis=1)
        s = (V-b)@ax
        g = np.exp(-(r/reach)**4)
        h += g*groove(s/wave+w0, width)
    return h


def common(V, N, m, mm, size, amp, seed):
    idx = poisson(V, size, seed)
    peb, cell = pebbles(V, idx, size)
    jit = np.random.default_rng(3).uniform(.75, 1.2, len(V))[cell]
    return peb*amp*jit, cell


def hypacrosaurus(V, m, mm, detail=True):
    x, y, z = V.T
    N = vnormals(V, m.F)
    H = m.head.local(V)
    hx, hy, hz = H.T
    inhead = (hx < .86) & (x < -2.95) & (z > 1.9)
    claw = m.tagged('claw', V) < .006
    eye = np.minimum.reduce([np.abs(np.linalg.norm(H-[.590, s*.101, .405], axis=1)-.036) for s in (-1, 1)]) < .004
    beak = inhead & (hx < .105-.25*np.clip(hz-.15, 0, 1)) & (hz < .235)
    crest = inhead & (hz > .455+.25*np.clip(.60-hx, -.2, .3)) & (hz > 1.35*hx-.44)
    low = ss(.95, .55, z)
    ridge = np.interp(x, [-2.1, -1.8, -1.5, -1.15, -.8, -.45, 0, .4, .85, 1.4, 2, 2.8, 3.6, 4.35, 4.95], [2.57, 2.85, 3.155, 3.365, 3.435, 3.425, 3.365, 3.27, 3.135, 2.955, 2.76, 2.535, 2.355, 2.195, 2.07])
    trunk = (x > -2.3) & (z > 1.05)
    fold = trunk*ss(ridge-.17, ridge-.10, z)
    h = np.zeros(len(V))
    if detail:
        # polygonal tubercles: smallest on shoulder/inner thigh, largest on tail and dorsal fold (Brown 1916)
        size = np.full(len(V), 1.28)
        size[x > .7] = 1.42
        size = np.where((x < -1.2) & (x > -2.3) & (z > 1.4), 1.10, size)
        size = np.where((x <= -2.1) & ~inhead, 1.0, size)
        size = np.where(inhead, .74, size)
        size = np.where(crest, .80, size)
        size = np.where((z < .95), .85, size)
        size = np.where(fold > .5, 1.5, size)
        size *= 1+.10*noise(V, 2.5, 9)
        a = np.where(z < .95, .11+.08*ss(.45, .95, z), .19)*np.where(inhead, .55, 1)*np.where(crest, .75, 1)
        p, cell = common(V, N, m, mm, size*mm, a*mm, 1)
        # belly under the pelvis: longitudinal rows of raised limpet-like cones 45 x 30 mm (true scale)
        ph = np.arctan2(y, 1.0)
        under = ss(.25, .6, -N[:, 2])*ss(-1.25, -1.0, x)*ss(.75, .45, x)*(z > 1.05)*(np.abs(y) < .42)
        rx, ry = .105, .085
        row = np.round(y/ry)
        ox = (x/rx+.5*(row % 2)) % 1-.5
        lim = np.clip(1-np.sqrt((ox*rx/.026)**2+((y-row*ry)/.019)**2), 0, 1)
        p = np.where(lim*under > .02, np.maximum(p, (.12+.45*lim**.6)*mm*under), p)
        h += p*~claw*~eye*~beak
        # skin folds at right angles to the spine across shoulder and ribs
        wob = noise(V*[1, 1, .45], 3.0, 2)*.55
        flank = ss(-2.25, -1.9, x)*ss(.05, -.45, x)*ss(1.25, 1.6, z)*ss(ridge-.35, ridge-.75, z)*(.45+.55*ss(-.7, -1.6, x))
        h += .30*mm*flank*groove((x+.16*(z-2.2))/.150+wob, .33)
        # vertical furrows over dorsal, sacral and front caudal spines
        fur = ss(-1.95, -1.6, x)*ss(1.6, 1.0, x)*ss(ridge-.55, ridge-.35, z)*ss(ridge+.02, ridge-.10, z)
        h += .26*mm*fur*groove(x/.094+.12*noise(V, 4, 4), .42)
        # neck: transverse creases, tightest at the throat
        nk = (~inhead)*ss(-1.95, -2.25, x)*ss(-3.05, -2.9, x)
        h += .24*mm*nk*groove((x*.76-z*.65)/.085+.5*noise(V, 5, 6), .30)*(.35+.65*ss(.2, -.6, N[:, 2]))
        P = m.pose
        ch = [tuple(np.array(P[k][i]) for i in t) for k in P for t in ((0, 1, 2), (1, 2, 3))]
        h += .24*mm*joint_folds(V, ch, .20, .052, .38)*~claw
        # crest and face: faint growth lines; beak ridges
        h += .10*mm*crest*groove((hx*.55+hz*.25)/.030+.3*noise(H, 12, 3), .5)
        h += .10*mm*beak*groove(np.arctan2(hy, .16-hx)*7, .35)
        h += .08*mm*claw*groove(y/.018, .5)
        # wattle-free soft undulation so muscles don't look airbrushed
        h += .16*mm*noise(V, 5.5, 8)*~claw*~eye*~beak
    # ------------- paint (after the supplied reference art)
    dark, mid, pale = np.array([.030, .030, .032]), np.array([.135, .130, .128]), np.array([.56, .49, .47])
    n1, n2 = noise(V, 9, 21, 3), noise(V, 3, 22, 2)
    vent = np.interp(x, [-2.2, -1.5, -1, -.4, .3, 1.0, 2, 3, 5], [1.35, 1.75, 1.90, 1.75, 2.10, 2.32, 2.28, 2.20, 2.1])
    up = ss(vent-.13, vent+.13, z+.06*n1+.05*n2)
    C = pale+(mid-pale)*up[:, None]
    LM = limbmask(V, m, (.30, .24, .16))
    sp1 = spots(V, (.40, .60, .185), (.155, .30, .052), 31)
    sp2 = spots(V+.03, (.19, .4, .13), (.045, .2, .020), 32)
    bl = np.maximum(ss(-.08, .22, sp1+.16*n1), .7*ss(-.05, .3, sp2+.2*n1))*ss(vent-.35, vent+.0, z)*ss(-2.3, -1.9, x)*ss(1.0, .5, x)
    ph = (x-.42*(z-2.3)*np.sign(.0+1))/.47+.12*n2
    bars = ss(.30, .55, np.sin(ph*2*np.pi)+.25*n1)*ss(.35, .75, x)
    legsp = ss(-.05, .25, spots(V, (.17, .3, .125), (.062, .2, .034), 33)+.15*n1)*LM*ss(.55, .8, z)*ss(1.75, 1.5, z)
    top = ss(ridge-.42, ridge-.12, z+.05*n1)*trunk*.6
    k = np.maximum.reduce([bl, bars, legsp, top])
    C = C+(dark-C)*k[:, None]
    sock = ss(.78, .62, z+.05*n1)*(z < 1.0)
    C = C+(dark-C)*sock[:, None]
    nk = ss(-1.95, -2.2, x+.05*n1)*(~inhead)
    C = C+(dark-C)*nk[:, None]
    tn = np.clip((x+3.0)/1.05, 0, 1)
    zn = np.interp(x, [-3.05, -2.86, -2.66, -2.42, -2.15, -1.95], [2.66, 2.545, 2.40, 2.19, 1.98, 1.80])
    st = np.exp(-((z-zn)/.050)**4)*ss(-1.85, -2.05, x)*(~inhead)*(np.abs(y) > .05)
    C = C+(pale-C)*np.clip(st, 0, 1)[:, None]
    hc = np.tile(dark, (len(V), 1))
    cheek = ss(.30, .36, hx+.45*(hz-.16))*ss(.80, .74, hx)*ss(.135, .16, hz-.02*n1)*ss(.395, .37, hz)
    band = np.exp(-((hz-(.40+.05*np.sin(hx*9)))/.028)**4)*(hx > .64)
    lip = np.exp(-((hz-(.165+.18*np.clip(hx-.15, 0, 1)))/.022)**4)*(hx > .12)*(hx < .4)
    hc += (pale-hc)*np.clip(cheek+band+lip, 0, 1)[:, None]
    org = np.array([.80, .16, .018])
    cb = ss(-.25, .15, np.sin((np.arctan2(hz-.42, hx-.62)*9.5))+.2*n1)
    hc = np.where(crest[:, None], dark+(org-dark)*cb[:, None], hc)
    nz = inhead & (hx > .05) & (hx < .34) & (hz > .62*hx+.095) & (np.abs(hy) > .03)
    hc = np.where(nz[:, None], np.array([.55, .27, .04]), hc)
    C = np.where(inhead[:, None], hc, C)
    C[beak] = (.10, .095, .09)
    C[claw] = (.20, .22, .26)
    C[eye] = (.75, .22, .01)
    pup = eye & (np.hypot(hx-.590, hz-.405) < .013)
    C[pup] = .004
    return h, N, np.clip(C, 0, 1)


def camptosaurus(V, m, mm, detail=True):
    x, y, z = V.T
    N = vnormals(V, m.F)
    H = m.head.local(V)
    hx, hy, hz = H.T
    inhead = (hx < .375) & (x < -1.58) & (z > 1.35)
    claw = m.tagged('claw', V) < .0022
    eye = np.minimum.reduce([np.abs(np.linalg.norm(H-[.243, s*.0435, .134], axis=1)-.020) for s in (-1, 1)]) < .0022
    beak = inhead & (hx < .052-.35*np.clip(hz-.045, 0, 1)) & (hz < .085)
    mane = m.tagged('mane', V) < .004
    ridge = np.interp(x, [-1.69, -1.6, -1.45, -1.3, -1.12, -.75, -.4, -.05, .25, .6, 1.0, 1.5, 2.1, 2.7], [1.69, 1.68, 1.594, 1.516, 1.525, 1.643, 1.708, 1.727, 1.675, 1.55, 1.405, 1.283, 1.175, 1.10])
    h = np.zeros(len(V))
    if detail:
        size = np.full(len(V), 1.05)
        size = np.where(x > .5, 1.15, size)
        size = np.where((x < -1.05) & ~inhead, .86, size)
        size = np.where(inhead, .62, size)
        size = np.where((z < .50) | ((x < -.75) & (z < .86)), .70, size)
        size *= 1+.10*noise(V, 4.5, 9)
        a = np.where((z < .5) | ((x < -.75) & (z < .86)), .095, .16)*np.where(inhead, .55, 1)
        p, cell = common(V, N, m, mm, size*mm, a*mm, 2)
        h += p*~claw*~eye*~beak*~mane
        P = m.pose
        for k in ('hindL', 'hindR'):     # transverse scutes down the front of metatarsus and toes
            t, r = limb(V, np.array(P[k][2]), np.array(P[k][3]))
            fr = (r < .062)*ss(.1, .3, t)*ss(1.25, 1.0, t)*ss(.1, .5, -N[:, 0]*.75+N[:, 2]*.35)
            h += .16*mm*fr*groove(t/.075, .3)
        toes = (z < .075)*(~claw)*ss(.35, .7, N[:, 2])*(np.abs(x+.12) < .5)
        h += .14*mm*toes*groove(x/.0165, .3)
        wob = noise(V*[1, 1, .45], 5.5, 2)*.55
        flank = ss(-1.2, -1.0, x)*ss(-.10, -.38, x)*ss(.84, .98, z)*ss(ridge-.10, ridge-.30, z)*(.4+.6*ss(-.45, -.95, x))
        h += .24*mm*flank*groove((x+.2*(z-1.2))/.078+wob, .32)
        nk = (~inhead)*ss(-1.02, -1.2, x)*ss(-1.70, -1.6, x)*~mane
        h += .20*mm*nk*groove((x*.76-z*.65)/.044+.5*noise(V, 9, 6), .30)*(.35+.65*ss(.2, -.6, N[:, 2]))
        ch = [tuple(np.array(P[k][i]) for i in t) for k in P for t in (((0, 1, 2), (1, 2, 3)) if len(P[k]) > 3 else ((0, 1, 2),))]
        h += .20*mm*joint_folds(V, ch, .10, .027, .38)*~claw
        h += .08*mm*beak*groove(np.arctan2(hy, .07-hx)*6, .35)
        h += .13*mm*noise(V, 10, 8)*~claw*~eye*~beak*~mane
        if 'mane' in m.tags:             # short raked bristles
            up = ss(ridge-.034, ridge-.006, z)
            h += mane*(~inhead)*mm*(.34*groove((x-.75*(z-ridge))/.0165+.5*noise(V, 14, 12), .55)*(.35+.65*up)+.10*up)
    dark, brn, pale = np.array([.030, .014, .009]), np.array([.150, .066, .024]), np.array([.56, .42, .29])
    n1, n2 = noise(V, 16, 21, 3), noise(V, 5, 22, 2)
    line = np.interp(x, [-1.2, -.9, -.4, 0, .2, .6, 1.2, 2, 2.7], [.92, .91, .93, 1.15, 1.17, 1.20, 1.17, 1.115, 1.08])
    zz = z+.012*n1
    C = pale+(brn*(1+.35*n2)[:, None]-pale)*ss(line-.012, line+.012, zz)[:, None]
    ln = np.exp(-((zz-line-.010)/.022)**4)*(x > .1)
    st = ss(.35, .6, np.sin(((x-.9*(z-1.3))/.085+.25*n2)*2*np.pi)+.2*n1)*ss(.12, .35, x)*ss(line, line+.03, z)
    spk = ss(-.05, .25, spots(V, (.075, .1, .052), (.021, .05, .012), 33)+.1*n1)*ss(-.35, -.5, x)*ss(1.2, 1.3, z)*(x > -1.02)
    off = 1-limbmask(V, m, (.135, .098, .085))*(x > -1.0)
    band = np.exp(-((x+1.06-.22*(z-1.25)+.01*n1)/.055)**4)*(z > .80)*off
    C = C+(dark-C)*np.clip(np.maximum.reduce([ln, st*.9, spk*.8, band]), 0, 1)[:, None]
    neck = ss(-1.09, -1.12, x-.22*(z-1.25))*(~inhead)*(z > .80)
    nb = ss(-1.18, -1.55, x+.5*(1.45-z)+.05*n1)
    nc = pale*1.05+(brn-pale)*nb[:, None]
    fk = ss(.0, .3, spots(V, (.045, .045, .04), (.0095,)*3, 35))*nb
    nc = nc+(pale*1.2-nc)*fk[:, None]
    C = C+(nc-C)*neck[:, None]
    LM = limbmask(V, m, (.135, .098, .085))
    legs = x > -.6
    th = LM*ss(1.02, .84, z+.03*n1)*legs
    lc = brn*.55+(pale*.62-brn*.55)*ss(.78, .55, z+.04*n1)[:, None]
    C = np.where((legs & (th > 0))[:, None], C+(lc-C)*th[:, None], C)
    db = np.exp(-((z-.80+.04*n1)/.095)**4)*LM*legs
    C = C+(dark-C)*(db*.9)[:, None]
    arm = (x < -.70) & (z < .93) & (LM > .5)
    P = np.array(m.pose['foreL'])
    w = (V-[P[1][0], 0, P[1][2]])@np.array([-.70, 0, -.70])
    ab = ss(-.1, .3, np.sin(w/.045*2*np.pi)+.3*n1)*ss(.0, .05, w)
    ac = brn+(pale-brn)*(ss(-.05, .06, w))[:, None]
    ac = ac+(dark-ac)*ab[:, None]
    armw = (LM*(x < -.70)*ss(.95, .86, z))[:, None]
    C = C+(ac-C)*armw
    hc = brn+(pale-brn)*ss(.045, .02, hz)[:, None]*.8
    hs = ss(.25, .55, np.sin((hx*1.0+.55*(hz-.1))/.052*2*np.pi)+.3*n1)*ss(.075, .10, hz+.15*(hx-.1))*(hx > .06)*(hx < .33)
    hc = hc+(pale*1.15-hc)*(hs*.85)[:, None]
    C = np.where(inhead[:, None], hc, C)
    C[beak] = (.045, .033, .028)
    C[claw] = (.018, .013, .011)
    C[mane & ~inhead] = C[mane & ~inhead]*.6
    C[eye] = (.30, .12, .02)
    C[eye & (np.hypot(hx-.243, hz-.134) < .008)] = .003
    return h, N, np.clip(C, 0, 1)
