#include "forms1.h"
#ifdef ALL
#include "forms2.h"
#ifdef F3
#include "forms3.h"
#endif
#ifdef F4
#include "forms4.h"
#endif
#endif
#include <memory>
struct Shot { const char *name; Form *f; double t0, in0, in1; float turb, stag, swirl; bool ready = false; float dim = 0; };
static std::vector<Shot> S;
static void timeline() {
  S.push_back({"prompt", new Prompt, 0, -1, 0, 0, 0, 0});
  S.push_back({"water", new Water, T_IMPACT, T_IMPACT - 3.3, T_IMPACT - 1.4, .22f, 1.2f, .0f});
  S.push_back({"galaxy", new Galaxy, T_GALAXY, T_GALAXY, T_GALAXY + 2.8, .35f, .6f, .5f});
  S.push_back({"whale", new Whale, T_WHALE + 1.6, T_WHALE - .4, T_WHALE + 2.0, .45f, .7f, 0});
#ifdef ALL
  S.push_back({"rocket", new Rocket, T_IGNITE, T_ROCKET - .4, T_ROCKET + 1.6, .4f, .7f, 0});
  S.push_back({"dna", new Dna, T_DNA, T_DNA - .5, T_DNA + .5, .35f, .4f, 0});
  S.push_back({"tree", new Tree, T_TREE, T_TREE - .5, T_TREE + .5, .3f, .4f, 0});
  S.push_back({"wings", new Wings, T_WINGS, T_WINGS - .5, T_WINGS + .5, .3f, .4f, 0, false, .6f});
  S.push_back({"scripts", new Scripts, T_SCRIPTS, T_SCRIPTS - .2, T_SCRIPTS + 2.0, .5f, .7f, 0});
#ifdef F3
  S.push_back({"proof", new Proof, T_PROOF, T_PROOF - .2, T_PROOF + 2.4, .35f, .9f, 0});
  S.push_back({"mind", new Mind, T_MIND, T_MIND, T_MIND + 2.8, .4f, .8f, 0});
  S.push_back({"eye", new Eye, T_LOOK, T_EYE, T_LOOK + .1, .3f, .7f, .6f});
#endif
#ifdef F4
  S.push_back({"walk", new Walk, T_WALK, T_DIVE + 4.6, T_WALK + 2.2, .5f, .6f, 0});
  S.push_back({"canvas", new Canvas, T_CANVAS, T_CANVAS, T_CANVAS + 3.0, .10f, .9f, 0});
  S.push_back({"dot", new Dot, T_COLLAPSE, T_COLLAPSE, T_COLLAPSE + 3.0, .25f, 1.0f, .8f});
  S.push_back({"card", new Card, T_CARD, T_CARD, T_CARD + 1.6, .12f, .8f, 0});
#endif
#endif
}
static Shot &ready(int i) { Shot &s = S[i]; if (!s.ready) { s.f->init(); s.ready = true; } return s; }
// ---- captions ------------------------------------------------------------------------------------------
static int CAPN; struct Capt { char id[17]; float t0, t1; int ch; float c[3], area; std::vector<float> xy; float cx, cy, hw, hh; }; static std::vector<Capt> C;
static void loadCaps() { FILE *f = fopen((BUILD + "/text.bin").c_str(), "rb"); int n; if (!f || fread(&n, 4, 1, f) != 1 || fread(&CAPN, 4, 1, f) != 1) exit(1);
  for (int i = 0; i < n; i++) { Capt c; c.id[16] = 0; if (fread(c.id, 1, 16, f) != 16 || fread(&c.t0, 4, 2, f) != 2 || fread(&c.ch, 4, 1, f) != 1 || fread(c.c, 4, 3, f) != 3 || fread(&c.area, 4, 1, f) != 1) exit(1); c.xy.resize(CAPN * 2); if (fread(c.xy.data(), 4, CAPN * 2, f) != (size_t)CAPN * 2) exit(1);
    float a = 1e9, b = -1e9, d = 1e9, e = -1e9; for (int j = 0; j < CAPN; j++) { a = std::min(a, c.xy[j * 2]); b = std::max(b, c.xy[j * 2]); d = std::min(d, c.xy[j * 2 + 1]); e = std::max(e, c.xy[j * 2 + 1]); } c.cx = (a + b) / 2; c.hw = (b - a) / 2; c.cy = (d + e) / 2; c.hh = (e - d) / 2; C.push_back(std::move(c)); } fclose(f); }
// ---- renderer --------------------------------------------------------------------------------------------
struct Px { float r, g, b, w; };
static int W, H; static float SC; static std::vector<Px> A, Q; static std::vector<float> Z; static std::vector<uint8_t> OUT;
static std::vector<float> KT[4 * 40 + 1]; static int KR[4 * 40 + 1];
static void kernels() { for (int q = 0; q <= 160; q++) { float r = std::max(.5f, q * .25f); int R = ceilf(r + .5f); KR[q] = R; int n = 2 * R + 1; auto &k = KT[q]; k.assign(n * n, 0); float s = 0; for (int y = -R; y <= R; y++) for (int x = -R; x <= R; x++) { float d = sqrtf(x * x + y * y); float w = r < 2.5f ? expf(-d * d / (r * r * .9f)) : ss(r + .6f, r - .8f, d) * (.75f + .5f * ss(r * .5f, r, d)); k[(y + R) * n + x + R] = w; s += w; } for (float &w : k) w /= s; } }
static inline void splat(std::vector<Px> &B, float x, float y, float rad, float r, float g, float b, float w) {
  if (rad < .8f) { x -= .5f; y -= .5f; int X = floorf(x), Y = floorf(y); if (X < 0 || Y < 0 || X >= W - 1 || Y >= H - 1) return; float u = x - X, v = y - Y; Px *p = &B[Y * W + X]; float a[4] = {(1 - u) * (1 - v), u * (1 - v), (1 - u) * v, u * v}; Px *q[4] = {p, p + 1, p + W, p + W + 1}; for (int i = 0; i < 4; i++) { q[i]->r += r * a[i]; q[i]->g += g * a[i]; q[i]->b += b * a[i]; q[i]->w += w * a[i]; } return; }
  int q = std::min(160, (int)(rad * 4 + .5f)), R = KR[q], n = 2 * R + 1, X = floorf(x), Y = floorf(y); if (X + R < 0 || Y + R < 0 || X - R >= W || Y - R >= H) return; const float *k = KT[q].data();
  int y0 = std::max(0, Y - R), y1 = std::min(H - 1, Y + R), x0 = std::max(0, X - R), x1 = std::min(W - 1, X + R);
  for (int j = y0; j <= y1; j++) { const float *kk = k + (j - Y + R) * n + (x0 - X + R); Px *p = &B[j * W + x0]; for (int i = x0; i <= x1; i++, p++, kk++) { float a = *kk; p->r += r * a; p->g += g * a; p->b += b * a; p->w += w * a; } } }
struct View { V p, f, r, u; float k, focus, ap; };
static View view(const Cam &c) { View v; v.p = c.pos; v.f = norm(c.tgt - c.pos); V up{0, 1, 0}; if (fabsf(v.f.y) > .995f) up = {0, 0, -1}; v.r = norm(cross(v.f, up)); v.u = cross(v.r, v.f); float s = sinf(c.roll), q = cosf(c.roll); V r = v.r * q + v.u * s, u = v.u * q - v.r * s; v.r = r; v.u = u; v.k = 540.f / tanf(c.fov * .5f * PI / 180); v.focus = c.focus; v.ap = c.ap; return v; }
static inline bool proj(const View &v, V p, float &x, float &y, float &d) { V q = p - v.p; d = dot(q, v.f); if (d < .03f) return false; float s = v.k / d; x = 960 + dot(q, v.r) * s; y = 540 - dot(q, v.u) * s; return true; }
static float flatAt(double t) {
#ifdef ALL
  if (t < T_CANVAS + 1.0) return 0; if (t < T_CANVAS + 3.0) return ss(T_CANVAS + 1.0, T_CANVAS + 3.0, t); if (t < T_COLLAPSE) return 1; return 1 - ss(T_COLLAPSE, T_COLLAPSE + .9, t);
#endif
  return 0; }
static void compose(double t, std::vector<Pt> &o, Cam &cam, float &expo) {
  static std::vector<Pt> a(N), b(N); int j = 0; while (j + 1 < (int)S.size() && S[j + 1].in0 <= t) j++; Shot &s = ready(j); float tb = t - s.t0; Cam cb = s.f->cam(tb); float eb = s.f->expo(tb);
  if (t >= s.in1 || j == 0) { s.f->eval(tb, o.data()); cam = cb; expo = eb; return; }
  Shot &p = ready(j - 1); float ta = t - p.t0; p.f->eval(ta, a.data()); s.f->eval(tb, b.data()); float m = clamp((t - s.in0) / (s.in1 - s.in0)); float mc = ss5(m); Cam ca = p.f->cam(ta);
  cam.pos = mix(ca.pos, cb.pos, mc); cam.tgt = mix(ca.tgt, cb.tgt, mc); cam.fov = mix(ca.fov, cb.fov, mc); cam.focus = mix(ca.focus, cb.focus, mc); cam.ap = mix(ca.ap, cb.ap, mc); cam.roll = mix(ca.roll, cb.roll, mc); expo = mix(p.f->expo(ta), eb, mc);
  for (int i = 0; i < N; i++) { float d = .55f * (i / (float)N) + .45f * rnd(i, 60); float q = ss5(m * (1 + s.stag) - s.stag * d); V P = mix(a[i].p, b[i].p, q); float h = 4 * q * (1 - q); if (h > 0) { P = P + flow(P * .8f, t * 1.3f) * (h * s.turb); if (s.swirl != 0) P = rotY(P, s.swirl * h); } Pt &r = o[i]; r.p = P; float dm = 1 - s.dim * h; r.r = mix(a[i].r, b[i].r, q) * dm; r.g = mix(a[i].g, b[i].g, q) * dm; r.b = mix(a[i].b, b[i].b, q) * dm; r.s = mix(a[i].s, b[i].s, q); r.k = q < .5f ? a[i].k * clamp(1 - q * 14) : b[i].k * clamp(1 - (1 - q) * 14); } }
struct CS { const Capt *c = nullptr, *from = nullptr; float t = 0; bool out = false; };
static CS capAt(int ch, double t) { CS r; const Capt *prev = nullptr; for (auto &c : C) if (c.ch == ch) { if (t >= c.t0 && t < c.t1) { r.c = &c; r.out = false; r.t = (t - c.t0) * (c.t1 - c.t0 < 1 ? 3 : 1); if (prev && c.t0 - prev->t1 < .35f) r.from = prev; return r; } if (t >= c.t1 && t < c.t1 + .7f) { r.c = &c; r.t = t - c.t1; r.out = true; } prev = &c; if (t < c.t0) break; } return r; }
static void frame(double t, float shutter) {
  static std::vector<Pt> o0(N), o1(N); Cam c0, c1; float ex, ex1; compose(t, o0, c0, ex); 
  bool still = flatAt(t) >= 1 && t > T_CANVAS + 3.4 && t < T_COLLAPSE - .1; if (!still && shutter > 0) compose(t + shutter, o1, c1, ex1); else { memcpy(o1.data(), o0.data(), sizeof(Pt) * N); c1 = c0; }
  View v0 = view(c0), v1 = view(c1); std::fill(A.begin(), A.end(), Px{0, 0, 0, 0}); std::fill(Q.begin(), Q.end(), Px{0, 0, 0, 0}); int zw = W / 2, zh = H / 2; std::fill(Z.begin(), Z.end(), 1e9f); float fl = flatAt(t), En = SC * SC * ex;
  CS cs[2] = {capAt(0, t), capAt(1, t)}; if (fl > .5f) cs[0].from = cs[1].from = nullptr;
  static std::vector<float> sx(N), sy(N), sd(N);
  for (int i = 0; i < N; i++) { float x, y, d; if (!proj(v0, o0[i].p, x, y, d)) { sd[i] = -1; continue; } sx[i] = x * SC; sy[i] = y * SC; sd[i] = d; if (o0[i].k > .3f) { int X = sx[i] * .5f, Y = sy[i] * .5f; if (X >= 1 && Y >= 1 && X < zw - 1 && Y < zh - 1) for (int a = -1; a < 2; a++) for (int b = -1; b < 2; b++) { float &z = Z[(Y + a) * zw + X + b]; if (d < z) z = d; } } }
  for (int i = 0; i < N; i++) {
    const Pt &p = o0[i]; int ch = (i & 7) == 0 ? 0 : (i & 7) == 4 ? 1 : -1; float keep = 1;
    if (ch >= 0 && cs[ch].c) { const CS &c = cs[ch]; int j = i >> 3; float X = c.c->xy[j * 2], Y = c.c->xy[j * 2 + 1], m, x = X, y = Y; float bx = sd[i] > 0 ? clamp(sx[i] / SC, -400, 2320) : -200, by = sd[i] > 0 ? clamp(sy[i] / SC, -300, 1380) : 540; float d = j / (float)CAPN;
      float wv = .22f * d + .13f * rnd(i, 61); m = c.out ? 1 - ss5((c.t - wv * .5f) / .45f) : ss5((c.t - wv) / .40f); if (c.from) { if (!c.out) { bx = c.from->xy[j * 2]; by = c.from->xy[j * 2 + 1]; } } 
      if (fl > .5f && t < T_COLLAPSE - .1) { bx = X; by = Y; } // nothing may move at the edge of your vision while you hold the dot
      float h = fl > .5f ? 0 : 4 * m * (1 - m); x = mix(bx, X, m); y = mix(by, Y, m) ; if (h > 0) { x += h * 26 * sinf(by * .013f + t * 2 + 6 * rnd(i, 62)); y += h * 26 * cosf(bx * .011f + t * 2 + 6 * rnd(i, 63)); }
      float w = c.c->area / CAPN * SC * SC * (c.from && !c.out ? 1 : m * m * m); keep = c.from && !c.out ? 0 : 1 - m; float cr = c.c->c[0], cg = c.c->c[1], cb = c.c->c[2]; if (c.from && !c.out) { cr = mix(c.from->c[0], cr, m); cg = mix(c.from->c[1], cg, m); cb = mix(c.from->c[2], cb, m); }
      if (ch == 1 && t < T_COLLAPSE + 1.5 && j < CAPN * .30f) { float q = ss(T_COLLAPSE + .5, T_COLLAPSE + 1.5, t); cr = cg = cb = q; }
      if (t > T_GREY && t < T_COLLAPSE + .2f && ch == 0) cr = cg = cb = .004f; 
      if (w > 1e-7f) splat(Q, x * SC, y * SC, 0, cr * w, cg * w, cb * w, w); if (keep < .002f) continue; }
    if (sd[i] < 0) continue; float vis = 1; float x = sx[i], y = sy[i], d = sd[i];
    if (p.k > .02f && fl < 1) { int X = x * .5f, Y = y * .5f; if (X >= 0 && Y >= 0 && X < zw && Y < zh) { float dz = d - Z[Y * zw + X]; float bias = p.k > .97f ? .0062f * d + .004f : .02f * d + .03f; vis = 1 - ss(bias, bias * 1.8f, dz) * std::min(1.f, p.k * 1.0f); } } else if (p.k >= 0 && fl < 1) { int X = x * .5f, Y = y * .5f; if (X >= 0 && Y >= 0 && X < zw && Y < zh && d > Z[Y * zw + X] * 1.02f + .05f) vis = .0f; }
    if (vis < .01f) continue; float e = En * keep * vis; float coc = v0.ap * fabsf(1 - v0.focus / d) * 1080; float rad = sqrtf(p.s * p.s + coc * coc) * SC;
    if (fl > 0) { float w = SC * SC * 1.98f; float rr = mix(rad, 1.5f * SC, fl); splat(A, x, y, std::max(.81f, rr), p.r * mix(e, w, fl), p.g * mix(e, w, fl), p.b * mix(e, w, fl), w * keep); continue; }
    float x1, y1, d1; int n = 1; if (proj(v1, o1[i].p, x1, y1, d1)) { x1 *= SC; y1 *= SC; float L = sqrtf(sq(x1 - x) + sq(y1 - y)); n = clamp(ceilf(L / std::max(.9f, rad * .8f)), 1, 14); } if (p.r + p.g + p.b <= 0) continue;
    if (rad > 40 * SC) rad = 40 * SC;
    for (int k = 0; k < n; k++) { float f = n > 1 ? (k + rnd(i, 70 + k)) / n : 0; splat(A, mix(x, x1, f), mix(y, y1, f), rad, p.r * e / n, p.g * e / n, p.b * e / n, 0); } }
  // bloom pyramid
  static std::vector<Px> L[7]; static int lw[7], lh[7]; float gw = 1 - fl;
  if (gw > 0) { L[0].resize(W * H); lw[0] = W; lh[0] = H; for (int i = 0; i < W * H; i++) { L[0][i] = {A[i].r + .30f * Q[i].r, A[i].g + .30f * Q[i].g, A[i].b + .30f * Q[i].b, 0}; }
    for (int l = 1; l < 7; l++) { int w = lw[l - 1] / 2, h = lh[l - 1] / 2, pw = lw[l - 1]; lw[l] = w; lh[l] = h; L[l].assign(w * h, {0, 0, 0, 0}); auto &P = L[l - 1]; std::vector<Px> tmp(w * h); for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { Px a = P[2 * y * pw + 2 * x], b = P[2 * y * pw + 2 * x + 1], c = P[(2 * y + 1) * pw + 2 * x], d = P[(2 * y + 1) * pw + 2 * x + 1]; tmp[y * w + x] = {(a.r + b.r + c.r + d.r) * .25f, (a.g + b.g + c.g + d.g) * .25f, (a.b + b.b + c.b + d.b) * .25f, 0}; }
      std::vector<Px> t2(w * h); const float g[3] = {.4f, .24f, .06f}; for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { Px s{0, 0, 0, 0}; for (int k = -2; k <= 2; k++) { Px &q = tmp[y * w + std::min(w - 1, std::max(0, x + k))]; float a = g[abs(k)]; s.r += q.r * a; s.g += q.g * a; s.b += q.b * a; } t2[y * w + x] = s; }
      for (int y = 0; y < h; y++) for (int x = 0; x < w; x++) { Px s{0, 0, 0, 0}; for (int k = -2; k <= 2; k++) { Px &q = t2[std::min(h - 1, std::max(0, y + k)) * w + x]; float a = g[abs(k)]; s.r += q.r * a; s.g += q.g * a; s.b += q.b * a; } L[l][y * w + x] = s; } }
    const float wl[7] = {0, .30f, .24f, .18f, .13f, .09f, .06f}; for (int l = 5; l >= 0; l--) { int w = lw[l], h = lh[l], w2 = lw[l + 1], h2 = lh[l + 1]; float up = l == 5 ? wl[6] : 1.f; for (int y = 0; y < h; y++) { float fy = clamp((y + .5f) * .5f - .5f, 0, h2 - 1.001f); int Y = fy; float v = fy - Y; for (int x = 0; x < w; x++) { float fx = clamp((x + .5f) * .5f - .5f, 0, w2 - 1.001f); int X = fx; float u = fx - X; Px &a = L[l + 1][Y * w2 + X], &b = L[l + 1][Y * w2 + X + 1], &c = L[l + 1][(Y + 1) * w2 + X], &d = L[l + 1][(Y + 1) * w2 + X + 1]; Px &q = L[l][y * w + x]; float s = l ? wl[l] : 0; float wa = (1 - u) * (1 - v) * up, wb = u * (1 - v) * up, wc = (1 - u) * v * up, wd = u * v * up;
          q.r = q.r * s + a.r * wa + b.r * wb + c.r * wc + d.r * wd; q.g = q.g * s + a.g * wa + b.g * wb + c.g * wc + d.g * wd; q.b = q.b * s + a.b * wa + b.b * wb + c.b * wc + d.b * wd; } } } }
  float dimA = 0; const Capt *dc = cs[0].c; if (dc) dimA = cs[0].out ? 1 - ss(0, .6f, cs[0].t) : (cs[0].from ? 1 : ss(0, .7f, cs[0].t)); bool mid = dc && fabsf(dc->cy - 540) < 20; uint32_t seed = (uint32_t)llround(t * 1000);
  auto enc = [](float x) { x = clamp(x); return x <= .0031308f ? 12.92f * x : 1.055f * powf(x, 1 / 2.4f) - .055f; }; auto tone = [](float x) { x *= .92f; return clamp((x * (2.51f * x + .03f)) / (x * (2.43f * x + .59f) + .14f)); };
  bool grey = t >= T_GREY && t < T_COLLAPSE;
  for (int y = 0; y < H; y++) for (int x = 0; x < W; x++) { int i = y * W + x; Px &a = A[i], &q = Q[i]; float c[3], f[3]; float X = (x + .5f) / SC, Y = (y + .5f) / SC; float al = 1 - expf(-3.2f * q.w), iw = q.w > 1e-6f ? 1 / q.w : 0; float qc[3] = {q.r * iw, q.g * iw, q.b * iw}; float av[3] = {a.r, a.g, a.b};
    if (gw > 0) { Px &b = L[0][i]; float vg = 1 - .30f * ss(.45f, 1.25f, sqrtf(sq((X - 960) / 960) + sq((Y - 540) / 540) * .8f)); float dm = 1; if (dimA > 0) dm = 1 - (mid ? .985f : .82f) * dimA * expf(-powf(fabsf(X - dc->cx) / (dc->hw + (mid ? 260 : 90)), 4) - powf(fabsf(Y - dc->cy) / (dc->hh + (mid ? 62 : 34)), 4)); float hv[3] = {a.r + b.r * .46f, a.g + b.g * .46f, a.b + b.b * .46f}; for (int k = 0; k < 3; k++) c[k] = tone(hv[k] * vg * dm); float m = std::max(c[0], std::max(c[1], c[2])), mn = std::min(c[0], std::min(c[1], c[2])); (void)m; (void)mn; }
    float iaw = a.w > 1e-6f ? 1 / a.w : 0; for (int k = 0; k < 3; k++) { f[k] = av[k] * iaw; float v = fl <= 0 ? c[k] : fl >= 1 ? f[k] : mix(c[k], f[k], fl); v = mix(v, qc[k], al); c[k] = enc(v) * 255; }
    float dz = still ? .5f : .5f + (rnd(i, seed) + rnd(i, seed + 7) - 1) * .8f; if (grey) { float g = c[1]; c[0] = c[2] = g; } for (int k = 0; k < 3; k++) OUT[i * 3 + k] = (uint8_t)clamp(c[k] + dz, 0, 255); } }
int main(int n, char **v) { // film BUILD still SCALE DIR t t t ... | film BUILD range SCALE FPS f0 f1 > rgb24
  if (n < 5) return 1; BUILD = v[1]; std::string mode = v[2]; SC = atof(v[3]); W = lround(1920 * SC); H = lround(1080 * SC); A.resize(W * H); Q.resize(W * H); Z.resize((W / 2) * (H / 2)); OUT.resize(W * H * 3); kernels(); timeline(); loadCaps();
  if (mode == "still") { for (int i = 5; i < n; i++) { double t = atof(v[i]); frame(t, .5f / 30); char b[512]; snprintf(b, 512, "%s/%07.2f.ppm", v[4], t); FILE *f = fopen(b, "wb"); fprintf(f, "P6 %d %d 255\n", W, H); fwrite(OUT.data(), 1, OUT.size(), f); fclose(f); } return 0; }
  if (mode == "mask") { // the last two walkers, standing, seen from behind: a silhouette for canvas.py
    Walk w; w.init(); Gait A_, B_, C_; w.gaits(56.5f, A_, B_, C_); B_.look = C_.look = 0; B_.ph = .25f; C_.ph = .25f; C_.x = B_.x; Walk::clasp(B_, 1, C_, 0, {.02f, .80f, .51f}, 0, -1); Pose P[2] = {pose(B_), pose(C_)}; FILE *f = fopen((BUILD + "/mask.bin").c_str(), "wb"); for (int i = 0; i < N; i++) if (w.at[i].t < 3) { At &a = w.at[i]; V n, p; float al; if (a.t == 2) p = w.scarf(P[0], a.u, a.v, a.w, 1.3f, .75f), p.z += (P[0].che.x - p.x) * -1.05f; else p = body(P[a.t == 0], {(int)a.w, a.u, a.v, a.q}, n, al); float o[2] = {p.z, p.y}; fwrite(o, 4, 2, f); } fclose(f); return 0; }
  double fps = atof(v[4]); int a = atoi(v[5]), b = atoi(v[6]); for (int i = a; i < b; i++) { static double last = -1; double t = i / fps; bool st = t > T_CANVAS + 3.4 && t < T_COLLAPSE - .1; (void)st; frame(t, .55f / fps); if (fwrite(OUT.data(), 1, OUT.size(), stdout) != OUT.size()) return 2; last = t; } return 0; }
