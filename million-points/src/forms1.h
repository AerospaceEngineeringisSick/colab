#pragma once
#include "core.h"
#include "shots.h"
// ---- the prompt: all points start inside the cursor and are left behind as it types -----------
struct Prompt : Form {
  std::vector<float> d; float area, kn, x0, adv; static constexpr float S = 1.f / 200;
  void init() override { d = load<float>("prompt.bin", N * 4); FILE *f = fopen((BUILD + "/prompt.meta").c_str(), "r"); if (fscanf(f, "%f %f %f %f", &area, &kn, &x0, &adv) != 4) exit(1); fclose(f);
    at.resize(N); for (int i = 0; i < N; i++) at[i] = {d[i * 4], d[i * 4 + 1], d[i * 4 + 2], d[i * 4 + 3], 0, 0, 0, i}; tm = 7; order(); }
  static float typed(float t) { // characters typed by time t: human, slightly uneven
    float x = clamp((t - 1.1f) / 5.0f); return x * 106.5f + 1.3f * sinf(x * 41) * sinf(x * PI) ; }
  void curs(float k, float &cx, float &cy) { if (k < 56) { cx = k; cy = 0; } else { cx = std::max(0.f, k - 62); cy = 1; } cx = x0 + floorf(cx) * adv + 3; cy = 470 + cy * 71.4f + 22; }
  void eval(float t, Pt *o) override {
    float k = typed(t), cx, cy; curs(k, cx, cy); float e = area / N * 1.5f, dim = ss(7.0f, 7.8f, t), drip = ss(float(T_IMPACT) - 4.1f, float(T_IMPACT) - 2.6f, t);
    float blink = (t < 1.1f || t > 6.2f) ? (fmodf(t, 1.0f) < .55f ? 1 : 0.0f) : 1; float left = clamp(1 - k / 104) ; 
    for (int i = 0; i < N; i++) { At &a = at[i]; float X, Y, r, g, b; float on = clamp((k - a.w) * 1.2f);
      if (on < 1) { float ux = rnd(a.t, 1), uy = rnd(a.t, 2); X = mix(cx + ux * 15, a.u, on * on); Y = mix(cy - 17 + uy * 34, a.v, on * on); float c = mix(.22f * blink / std::max(left, .05f), 1.f, on); r = .75f * c; g = .86f * c; b = 1.0f * c; }
      else { X = a.u; Y = a.v; float w = a.q; float l = mix(1, w > 0 ? 1.7f : .13f, dim); r = l * mix(.75f, w > 0 ? 1.35f : .75f, dim); g = l * mix(.86f, w > 0 ? .86f : .86f, dim); b = l * mix(1.f, w > 0 ? .42f : 1.f, dim);
        if (w > 0) Y += drip * drip * 60 * rnd(a.t, 3) * rnd(a.t, 4); }
      o[i] = {{(X - 960) * S, (540 - Y) * S, 0}, r * e, g * e, b * e, 0, 0}; } }
  Cam cam(float t) override { float z = 540 * S / tanf(16 * PI / 180); return {{0, 0, z}, {0, 0, 0}, 32, z, 0, 0}; }
};
// ---- one drop, then a sea ------------------------------------------------------------------------
struct Water : Form { // t = seconds since impact
  static float drop(float t) { const float G = 13.95f, H0 = .5f * G; return t > -1 ? H0 - .5f * G * sq(t + 1) : H0 + .02f * sinf(t * 5); }
  static constexpr float g0 = 9.f;
  void init() override { QJ = 0.0025f; at.resize(N); for (int i = 0; i < N; i++) { At a{}; a.t = qr(i, 0) < .13f ? 1 : 0; float r = 13 * powf(qr(i, 1), .66f); a.u = r; a.v = qr(i, 2) * TAU; a.w = qr(i, 3); a.q = rnd(i, 4);
      a.r = rnd(i, 5); a.g = rnd(i, 6); a.b = powf(rnd(i, 7), 6); at[i] = a; } tm = 5; cell = .1f; order(); }
  static float h(float r, float t) { if (t <= 0) return 0; float s = 0; float on = ss(.05f, .6f, t); const float K[4] = {2.2f, 3.6f, 5.5f, 8.f}, A[4] = {.16f, .13f, .08f, .035f};
    for (int j = 0; j < 4; j++) { float k = K[j], w = sqrtf(9.f * k), vg = .5f * w / k, front = vg * t; s += A[j] * cosf(k * r - w * t) * gau(r - front, .5f + .33f * t) / sqrtf(.35f + r) * expf(-t * .16f * (1 + j * .3f)); }
    float cav = -.62f * gau(r, .16f + .34f * ss(0, .4f, t)) * gau(t - .26f, .15f) * ss(0, .1f, t), jet = 1.75f * gau(r, .085f + .05f * ss(.6f, 1.3f, t)) * gau(t - .86f, .20f) + .30f * gau(r, .30f) * gau(t - .80f, .22f); return s * 2.1f * on + cav + jet; }
  void eval(float t, Pt *o) override {
    float T = std::max(t, 0.f); V L = norm(V{-.25f, .32f, -1.f}); V eye = cam(t).pos; float glow = .5f + 2.6f * expf(-T * 1.5f);
    for (int i = 0; i < N; i++) { At &a = at[i]; 
      { float ax = cosf(a.v), az = sinf(a.v); // falling drop
        if (t < 0) { float u = 2 * a.w - 1, R = .15f * cbrtf(a.q), th = a.v, s = sqrtf(1 - u * u); float y; float yy = R * u; float st = 1 + 2.3f * std::max(0.f, yy) * (1 + 2 * rnd(i, 9));
          V nn{s * cosf(th), u, s * sinf(th)}; float hl = powf(std::max(0.f, dot(nn, norm(V{-.5f, .6f, .7f}))), 6); float rim = powf(1 - fabsf(nn.z), 2.f); float e = 1.7e-2f * (.25f + rim + 3 * hl);
          y = drop(t);
          o[i] = {{R * s * cosf(th) / sqrtf(st), y + yy * st + .16f, R * s * sinf(th) / sqrtf(st)}, e * 1.3f, e * .9f, e * .5f, 0, 0}; continue; }
        if (a.t == 1) { // crown & spray: real ballistic arcs
          float sp = .5f + .5f * cosf(a.v * 17 + 2 * sinf(a.v * 3)); float v0 = (1.5f + 2.6f * a.w * (.35f + .65f * sp * sp)) * 1.0f, vr = .75f + .95f * a.q * (1 - .4f * a.w); float r0 = .18f; float dl = .05f + .30f * a.r * a.r; float tt = std::max(0.f, T - dl); float y = v0 * tt - .5f * 6.2f * tt * tt, r = r0 + vr * tt * (1 + .25f * a.b);
          if (y > -.02f && T < 3) { float c = .55f * (.4f + 1.6f * a.b + sp * .5f) * ss(0, .1f, T); float f = expf(-T * .8f); o[i] = {{r * ax, y, r * az}, c * mix(.65f, 1.4f, f), c * mix(.85f, 1.05f, f), c * mix(1.2f, .65f, f), a.b * 1.5f, 0}; continue; }
          float rr = 1 + 11 * a.w; float y2 = h(rr, T); o[i] = {{rr * ax, y2, rr * az}, .003f, .006f, .010f, 0, .5f}; continue; }
        float r = a.u * mix(.15f, 1.f, ss(0, .55f, T * (1.25f - a.u * .02f))); float e = .02f, H = h(r, T), dh = (h(r + e, T) - H) / e;
        float x = r * ax, z = r * az, wv = .015f * (sinf(x * 1.7f + t) + sinf(z * 2.1f - t * 1.3f)), wx = .026f * cosf(x * 1.7f + t), wz = .031f * cosf(z * 2.1f - t * 1.3f); V p{x, H + wv, z};
        V n = norm(V{-dh * ax - wx, 1, -dh * az - wz}); V vv = norm(eye - p); V hv = norm(L + vv); float spc = powf(std::max(0.f, dot(n, hv)), 60) * 2.2f, fr = powf(1 - std::max(0.f, dot(n, vv)), 4); float cr = clamp(H * 3.2f, 0, 1.5f);
        float d = .16f * (.55f + .45f * a.w); float near = expf(-r * .22f); 
        float R_ = d * (.10f + 1.7f * spc + .22f * fr + .55f * cr + glow * near * near * 1.2f), G = d * (.30f + 1.9f * spc + .5f * fr + 1.0f * cr + glow * near * near * .72f), B = d * (.72f + 2.2f * spc + 1.0f * fr + 1.6f * cr + glow * near * near * .35f);
        float fd = 1 - ss(7, 13, r); o[i] = {p, R_ * fd * 2.4f, G * fd * 2.4f, B * fd * 2.4f, 0, .9f}; } } }
  Cam cam(float t) override { float z = 540.f / 200 / tanf(16 * PI / 180); if (t < -.35f) return {{0, 6.975f, z}, {0, 6.975f, 0}, 32, z, 0, 0}; // it falls out of one shot...
    if (t < 0) return {{0, 1.65f, 7.2f}, {0, .55f, 0}, 32, 7.2f, 0, 0}; // ...and into the next
    float k = ss(0, 7, t); return {{1.2f * k, 1.65f + 1.3f * k, 7.2f - .6f * k}, {0, .55f - .35f * k, 0}, 32, 6.9f, .020f * ss(0, 2, t)}; }
};
// ---- galaxy -----------------------------------------------------------------------------------------
struct Galaxy : Form {
  void init() override { at.resize(N); for (int i = 0; i < N; i++) { At a{}; float k = rnd(i, 0), R, th, y; float m = 1.4f; float tw = 3.1f; 
      if (k < .17f) { float r = .62f * powf(rnd(i, 1), 1.5f) ; float c = 2 * rnd(i, 2) - 1, s = sqrtf(1 - c * c); th = rnd(i, 3) * TAU; R = r * s * 1.15f; y = r * c * .62f; float l = m * (.7f + rnd(i, 4)); a.r = 1.25f * l; a.g = .88f * l; a.b = .52f * l; }
      else { R = .28f - logf(1 - rnd(i, 1) * .985f) * 1.12f; int arm = rnd(i, 2) < .56f ? (rnd(i, 3) < .5f) : 2 + (rnd(i, 3) < .5f); float sp = .20f + .06f * R; float off = gs(i, 5); if (rnd(i, 6) < .30f) off *= 4.2f; 
        th = tw * logf(R + .35f) + arm * PI + (arm > 1 ? PI * .5f + .3f : 0) + off * sp; y = gs(i, 7) * .035f * (1 + .5f * R); float X = R * cosf(th), Z = R * sinf(th); float cl = fbm(X * 3.1f + 5, Z * 3.1f, 2.5f, 4); cl = ss(.30f, .68f, cl);
        float w = expf(-fabsf(off)); float l = (.35f + 1.5f * cl) * (.55f + rnd(i, 8) * .8f); V c = mix(V{1.15f, .78f, .55f}, V{.42f, .66f, 1.30f}, ss(.35f, 1.9f, R)); if (cl > .62f && rnd(i, 9) < .16f * w) c = {1.7f, .38f, .75f}; if (rnd(i, 10) < .008f) l *= 11; a.r = c.x * l; a.g = c.y * l; a.b = c.z * l; }
      a.u = R; a.v = th; a.w = y; a.q = 1; if (rnd(i, 11) < .05f) { a.t = 1; float c = 2 * rnd(i, 12) - 1; a.u = 9 + 14 * rnd(i, 13); a.v = rnd(i, 14) * TAU; a.w = c; float l = .3f + 6 * powf(rnd(i, 15), 14); a.r = l; a.g = l * .95f; a.b = l * 1.05f; }
      at[i] = a; } tm = 0; order(); }
  void eval(float t, Pt *o) override { const float e = 3.7e-2f; for (int i = 0; i < N; i++) { At &a = at[i]; if (a.t) { float s = sqrtf(1 - a.w * a.w); o[i] = {{a.u * s * cosf(a.v), a.u * a.w, a.u * s * sinf(a.v)}, a.r * e * 4, a.g * e * 4, a.b * e * 4, 0, 0}; continue; }
      float th = a.v - t * .30f / (a.u + .55f); o[i] = {{a.u * cosf(th), a.w, a.u * sinf(th)}, a.r * e, a.g * e, a.b * e, 0, 0}; } }
  Cam cam(float t) override { float k = t / 9; float az = .5f + k * .75f, el = mix(1.05f, .36f, ss(0, 9, t)), d = mix(7.4f, 5.0f, ss(-1, 9, t)); return {{d * cosf(el) * sinf(az), d * sinf(el), d * cosf(el) * cosf(az)}, {0, -.12f, 0}, 36, d, .02f, -.12f + .1f * k}; }
};
// ---- humpback -----------------------------------------------------------------------------------------
struct Whale : Form { // body along x, nose +x ; s=0 nose .. 1 tail stock
  static constexpr float Lb = 5.2f;
  static float rh(float s) { static const float X[] = {0, .02f, .06f, .14f, .26f, .40f, .54f, .68f, .80f, .90f, 1}, Y[] = {.004f, .026f, .050f, .082f, .112f, .121f, .108f, .076f, .046f, .027f, .020f}; return tab(X, Y, s); }
  static float rw(float s) { static const float X[] = {0, .02f, .06f, .14f, .26f, .40f, .54f, .68f, .80f, .90f, 1}, Y[] = {.004f, .034f, .064f, .092f, .112f, .116f, .098f, .062f, .032f, .015f, .010f}; return tab(X, Y, s); }
  V spine(float s, float t, V &fw, V &up) const { auto P = [&](float q) { float A = .010f + .085f * powf(std::max(q, 0.f), 2.2f) + .02f * (1 - q) * (1 - q); return V{(.45f - q) * Lb, Lb * A * sinf(2.05f * t - q * 4.2f), Lb * .012f * sinf(t * .7f - q * 2)}; };
    V p = P(s), d = P(s - .01f) - P(s + .01f); fw = norm(d); V z{0, 0, 1}; up = norm(cross(z, fw)); return p; }
  void init() override { QJ = 0.004f; at.resize(N); std::vector<float> cs(513, 0); for (int j = 0; j < 512; j++) cs[j + 1] = cs[j] + rh((j + .5f) / 512) + rw((j + .5f) / 512) + .004f;
    for (int i = 0; i < N; i++) { At a{}; float k = qr(i, 0); a.q = rnd(i, 9); if (k < .52f) { a.t = 0; float q = qr(i, 1) * cs[512]; int j = std::upper_bound(cs.begin(), cs.end(), q) - cs.begin() - 1; j = std::min(j, 511); a.u = (j + (q - cs[j]) / (cs[j + 1] - cs[j])) / 512; a.v = qr(i, 2) * TAU; }
      else if (k < .64f) { a.t = 1; a.u = qr(i, 1); a.v = qr(i, 2) * 2 - 1; a.w = qr(i, 3) < .5f ? -1 : 1; } else if (k < .73f) { a.t = 2; a.u = sqrtf(qr(i, 1)) ; a.v = qr(i, 2) * 2 - 1; a.w = qr(i, 3) < .5f ? -1 : 1; a.u = qr(i, 1); }
      else if (k < .90f) { a.t = 3; a.u = (qr(i, 1) - .5f) * 26; a.v = (qr(i, 2) - .5f) * 24 - 4; } else if (k < .975f) { a.t = 4; int c = qr(i, 1) * 15; a.r = c; a.u = qr(i, 2); a.v = gs(i, 3); a.w = gs(i, 5); } else { a.t = 5; a.u = (qr(i, 1) - .5f) * 14; a.v = (qr(i, 2) - .5f) * 8; a.w = (qr(i, 3) - .5f) * 12; }
      at[i] = a; } tm = 2; order(); }
  static float caust(float x, float z, float t) { float s = 0; V p{x * 1.5f, z * 1.5f, 0}; for (int j = 0; j < 3; j++) { float a = j * 2.1f; float q = sinf(p.x * cosf(a) + p.y * sinf(a) + t * 1.3f + 1.6f * sinf(p.y * cosf(a) * .8f - p.x * sinf(a) * .7f + t * .8f + j)); s += q; } s = 1 - fabsf(s) * .62f; return s > 0 ? s * s * s : 0; }
  void eval(float t, Pt *o) override { V L = norm(V{.25f, 1, .30f}); V eye = cam(t).pos; const float surf = 3.0f; 
    for (int i = 0; i < N; i++) { At &a = at[i]; V p, n, fw, up, c; float e = .62f; float k = 1; V zz{0, 0, 1};
      if (a.t == 0) { V P = spine(a.u, t, fw, up); float H = rh(a.u) * Lb, W = rw(a.u) * Lb; float cy = cosf(a.v), cz = sinf(a.v); // cy>0 back
        float low = cy < 0 ? 1.12f : 1.f; float pouch = cy < 0 ? .20f * gau(a.u - .20f, .12f) : -.10f * gau(a.u - .06f, .06f); float yy = cy * H * low * (1 + pouch), z = cz * W * (1 - .10f * fabsf(cy)); float hump = .055f * Lb * std::max(0.f, 1 - fabsf(a.u - .655f + .02f * cy) / .055f) * powf(std::max(0.f, cy), 24); yy += hump;
        p = P + up * yy + zz * z; n = norm(up * (cy / H) + zz * (cz / W)); float ven = ss(.12f, -.45f, cy); float gr = ven * ss(.62f, .45f, a.u) * ss(.015f, .05f, a.u); float gv = .5f + .5f * cosf(a.v * 46); c = mix(V{.20f, .34f, .50f}, V{.95f, 1.02f, 1.05f}, ven * ss(.8f, .5f, a.u) * .85f);
        float gl = mix(1, .25f + 1.05f * gv * gv, gr); float mot = .7f + .6f * fbm(a.u * 22, cy * 3, cz * 3, 3); c = c * (gl * mot); float mouth = gau(cy + .10f + a.u * 1.3f - .12f, .05f) * ss(.17f, .14f, a.u); c = c * (1 - .8f * mouth); V ed{0, 0, 0}; float de = sq((a.u - .175f) / .008f) + sq((cy + .28f) / .06f); if (de < 1) c = V{.02f, .02f, .03f}; else if (de < 2.6f) c = c * 1.6f;
        if (a.u < .11f && cy > .1f && rnd(i, 21) < .4f) { float kn = vn(a.u * 170, a.v * 9, 3); if (kn > .72f) c = c * 1.7f; } }
      else if (a.t == 1) { V P = spine(.29f, t, fw, up); float sd = a.w; float flap = .30f * sinf(1.02f * t + .6f) - .28f; float u = a.u, ch = .098f * Lb * (sqrtf(std::max(0.f, 1 - powf(u, 3.2f))) * (1 - .42f * u) + .02f) * .62f; float kn = .010f * Lb * powf(.5f + .5f * sinf(u * 34), 2) * (a.v > .6f ? 1 : 0); float cx = -.10f * Lb * u - .16f * Lb * u * u; 
        V q{cx + a.v * ch + kn, .012f * Lb * (1 - a.v * a.v) * (1 - u) * (a.q < .5f ? 1 : -1), u * .335f * Lb}; float bend = .28f * u * sinf(1.02f * t - .3f); float ca = cosf(flap + bend), sa = sinf(flap + bend); V r{q.x, q.y * ca + q.z * sa, (q.z * ca - q.y * sa) * sd}; p = P + fw * r.x + up * (r.y - .055f * Lb) + zz * (r.z + sd * .085f * Lb); n = norm(up * (ca * (a.q < .5f ? 1.f : -1.f)) + zz * (-sa * sd * (a.q < .5f ? 1 : -1)) + fw * (a.v * .4f)); float mo = fbm(u * 9, a.v * 3 + sd * 5, 1, 3); c = mix(V{.85f, .95f, 1.0f}, V{.25f, .4f, .55f}, ss(.5f, .68f, mo) * (a.q < .5f ? 1 : .3f)); e *= .50f; }
      else if (a.t == 2) { V P = spine(1.0f, t, fw, up); float sd = a.w, u = a.u; float ch = .115f * Lb * (1 - powf(u, 1.7f)) * .5f + .004f; float cx = -.012f * Lb - .115f * Lb * powf(u, 1.35f) - .02f * Lb * (1 - u) ; float notch = a.v < 0 ? .030f * Lb * expf(-u * 9) : 0; float ser = a.v < -.85f ? .006f * sinf(u * 60) * Lb : 0; float pit = .55f * cosf(2.05f * t - 4.2f + .5f); V q{cx + a.v * ch + notch + ser, .02f * u * Lb * sinf(2.05f * t - 5.0f), u * .185f * Lb * sd}; V f2 = fw * cosf(pit) + up * sinf(pit), u2 = up * cosf(pit) - fw * sinf(pit); p = P + f2 * q.x + u2 * q.y + zz * q.z; n = u2 * (a.q < .5f ? 1.f : -1.f); c = V{.26f, .42f, .6f} * (a.q < .5f ? 1 : 2.1f) * (.7f + .6f * fbm(u * 8, a.v * 4, 2, 3)); e *= .55f; }
      else if (a.t == 3) { float x = a.u, z = a.v; float w = .10f * (sinf(x * .9f + t) + sinf(z * 1.2f - t * .9f) + .5f * sinf(x * 2.1f + z * 1.7f + t * 1.6f)); p = {x, surf + w, z}; float cu = caust(x * .8f, z * .8f, t); float d = sqrtf(x * x + z * z); float f = expf(-sq((x - 1.0f) / 5.5f) - sq((z + 1) / 5.5f)); e *= (.10f + 2.6f * cu) * (.12f + 1.9f * f) * ss(14, 8, d); o[i] = {p, .42f * e, .86f * e, 1.05f * e, .3f, 0}; continue; }
      else if (a.t == 4) { int c_ = a.r; float bx = (rnd(c_, 40) - .5f) * 9, bz = (rnd(c_, 41) - .5f) * 7 - 1.5f; float wd = .10f + .22f * rnd(c_, 42); float y = surf - a.u * 6.5f; float sl = (surf - y); p = {bx + sl * .28f + a.v * wd * (1 + .12f * sl), y, bz + sl * .1f + a.w * wd}; float fl = .55f + .45f * sinf(t * (.5f + rnd(c_, 43)) + c_ * 2.f); e *= 2.4f * fl * expf(-a.u * 2.3f); o[i] = {p, .30f * e, .72f * e, 1.0f * e, 1.2f, 0}; continue; }
      else { p = V{a.u, a.v, a.w}; p.x = fmodf(p.x - t * .55f + 70, 14) - 7; p.y += .1f * sinf(t + a.u * 3); e *= .85f; o[i] = {p, .5f * e, .8f * e, 1.f * e, .2f, 0}; continue; }
      V v = norm(eye - p); if (dot(n, v) < 0 && a.t) n = n * -1.f; float nl = dot(n, L), wrap = clamp(nl * .62f + .38f); float cu = caust(p.x + p.y * .2f, p.z, t); float rim = powf(1 - clamp(fabsf(dot(n, v))), 3.2f); float amb = .10f + .10f * clamp(-n.y); float l = amb * .8f + wrap * wrap * (.80f + 2.6f * cu * clamp(nl)); 
      o[i] = {p, e * (c.x * l + rim * .05f) , e * (c.y * l + rim * .17f), e * (c.z * l + rim * .27f), .95f, k}; } }
  Cam cam(float t) override { float az = mix(.95f, -.10f, ss(-1.5f, 8.5f, t)); float d = mix(6.6f, 7.4f, ss(0, 8, t)); float el = mix(-.30f, -.16f, ss(0, 8, t)); return {{d * sinf(az) * cosf(el) + .2f, d * sinf(el) , d * cosf(az) * cosf(el)}, {-.05f, .10f, 0}, 38, d - .4f, .028f, .05f * sinf(t * .4f)}; }
};
