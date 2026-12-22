// One set of 2^20 points. Every form below is a function (index, time) -> position, colour.
#pragma once
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstdint>
#include <cstring>
#include <vector>
#include <string>
#include <algorithm>
#include <functional>
static const int N = 1 << 20;
static const float PI = 3.14159265358979f, TAU = 6.28318530717959f;
struct V { float x, y, z; };
static inline V operator+(V a, V b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
static inline V operator-(V a, V b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
static inline V operator*(V a, float s) { return {a.x * s, a.y * s, a.z * s}; }
static inline V operator*(V a, V b) { return {a.x * b.x, a.y * b.y, a.z * b.z}; }
static inline float dot(V a, V b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
static inline V cross(V a, V b) { return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x}; }
static inline float len(V a) { return sqrtf(dot(a, a)); }
static inline V norm(V a) { return a * (1.f / (len(a) + 1e-9f)); }
static inline float clamp(float x, float a = 0, float b = 1) { return x < a ? a : x > b ? b : x; }
static inline float mix(float a, float b, float t) { return a + (b - a) * t; }
static inline V mix(V a, V b, float t) { return a + (b - a) * t; }
static inline float ss(float x) { x = clamp(x); return x * x * (3 - 2 * x); }
static inline float ss(float a, float b, float x) { return ss((x - a) / (b - a)); }
static inline float ss5(float x) { x = clamp(x); return x * x * x * (x * (x * 6 - 15) + 10); }
static inline float sq(float x) { return x * x; }
static inline float gau(float x, float s) { x /= s; return expf(-x * x * .5f); }
static inline uint32_t hs(uint32_t a) { a ^= a >> 16; a *= 0x7feb352dU; a ^= a >> 15; a *= 0x846ca68bU; a ^= a >> 16; return a; }
static inline float rnd(uint32_t i, uint32_t k) { return (hs(i * 0x9E3779B1U + k * 0x85EBCA77U + 0x1234567U) >> 8) * (1.f / 16777216.f); }
// low-discrepancy versions of rnd(i, 0..3): surfaces fill evenly instead of looking like static.
// 1 and 2 are the 2-D plastic pair. (The 3-D triple bands when a surface uses only two of it: 35a - b = 27.9999)
static float QJ = .004f; // jitter that breaks up the lattice; set per form to about its point spacing
static inline float qr(uint32_t i, int k) { static const uint32_t A[4] = {4096u, 3242174889u, 2447445414u, 224095320u}; if (!k) return (i + .5f) / N; float v = (i * A[k] + 0x5bd1e995u * k) * (1.f / 4294967296.f) + (rnd(i, 300 + k) - .5f) * 2 * QJ; return v - floorf(v); }
static inline float gs(uint32_t i, uint32_t k) { float u = rnd(i, k) + 1e-7f, v = rnd(i, k + 977); return sqrtf(-2 * logf(u)) * cosf(TAU * v); }
static inline float vh(int x, int y, int z) { return (hs(x * 73856093u ^ y * 19349663u ^ z * 83492791u) >> 8) * (1.f / 16777216.f); }
static inline float vn(float x, float y, float z) { // value noise 0..1
  int X = floorf(x), Y = floorf(y), Z = floorf(z); float u = ss(x - X), v = ss(y - Y), w = ss(z - Z);
  return mix(mix(mix(vh(X, Y, Z), vh(X + 1, Y, Z), u), mix(vh(X, Y + 1, Z), vh(X + 1, Y + 1, Z), u), v),
             mix(mix(vh(X, Y, Z + 1), vh(X + 1, Y, Z + 1), u), mix(vh(X, Y + 1, Z + 1), vh(X + 1, Y + 1, Z + 1), u), v), w);
}
static inline float fbm(float x, float y, float z, int o = 4) { float s = 0, a = .5f; for (int i = 0; i < o; i++) { s += a * vn(x, y, z); x = x * 2.03f + 17.1f; y = y * 2.03f + 3.7f; z = z * 2.03f + 9.2f; a *= .5f; } return s; }
static inline V flow(V p, float t) { // cheap divergence-free-ish turbulence
  V a{sinf(p.y * 1.3f + t) + cosf(p.z * 1.1f - t * .7f), sinf(p.z * 1.2f + t * .8f) + cosf(p.x * 1.4f + t * .5f), sinf(p.x * 1.1f - t * .6f) + cosf(p.y * 1.5f + t * .9f)};
  V q = p * 2.7f + a * .8f;
  V b{sinf(q.y - t * 1.1f) + cosf(q.z + t), sinf(q.z + t * .9f) + cosf(q.x - t * .8f), sinf(q.x + t * 1.2f) + cosf(q.y - t)};
  return a * .7f + b * .33f;
}
static inline V rotX(V p, float a) { float c = cosf(a), s = sinf(a); return {p.x, c * p.y - s * p.z, s * p.y + c * p.z}; }
static inline V rotY(V p, float a) { float c = cosf(a), s = sinf(a); return {c * p.x + s * p.z, p.y, -s * p.x + c * p.z}; }
static inline V rotZ(V p, float a) { float c = cosf(a), s = sinf(a); return {c * p.x - s * p.y, s * p.x + c * p.y, p.z}; }
template <int K> static float tab(const float (&xs)[K], const float (&ys)[K], float x) { // smooth table
  if (x <= xs[0]) return ys[0]; for (int i = 1; i < K; i++) if (x < xs[i]) { float t = (x - xs[i - 1]) / (xs[i] - xs[i - 1]); 
    float m0 = i > 1 ? (ys[i] - ys[i - 2]) / (xs[i] - xs[i - 2]) : (ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1]);
    float m1 = i < K - 1 ? (ys[i + 1] - ys[i - 1]) / (xs[i + 1] - xs[i - 1]) : (ys[i] - ys[i - 1]) / (xs[i] - xs[i - 1]); float h = xs[i] - xs[i - 1];
    float t2 = t * t, t3 = t2 * t; return (2 * t3 - 3 * t2 + 1) * ys[i - 1] + (t3 - 2 * t2 + t) * h * m0 + (-2 * t3 + 3 * t2) * ys[i] + (t3 - t2) * h * m1; }
  return ys[K - 1];
}
struct Pt { V p; float r, g, b, s, k; };         // position, radiance, softness(px), solidity 0..1
struct At { float u, v, w, q, r, g, b; int t; };  // per-point constants of a form
struct Cam { V pos, tgt; float fov = 32, focus = 5, ap = 0, roll = 0; };
static std::string BUILD;
template <class T> static std::vector<T> load(const std::string &f, size_t n) { std::vector<T> v(n); FILE *h = fopen((BUILD + "/" + f).c_str(), "rb"); if (!h || fread(v.data(), sizeof(T), n, h) != n) { fprintf(stderr, "bad %s\n", f.c_str()); exit(1); } fclose(h); return v; }
struct Form {
  std::vector<At> at; float tm = 0; float cell = .35f; // time used to order the points, morton cell
  virtual void init() = 0; virtual void eval(float t, Pt *o) = 0; virtual Cam cam(float t) = 0; virtual ~Form() {}
  virtual float expo(float t) { return 1; }
  void order() { // index order follows space, so neighbours travel together when one form becomes the next
    std::vector<Pt> o(N); eval(tm, o.data()); std::vector<std::pair<uint64_t, int>> k(N);
    auto sp = [](uint64_t v) { v &= 1023; v = (v | v << 16) & 0x30000FF; v = (v | v << 8) & 0x300F00F; v = (v | v << 4) & 0x30C30C3; return (v | v << 2) & 0x9249249; };
    for (int i = 0; i < N; i++) { auto q = [&](float x) { return (uint64_t)clamp((x + 8 + (rnd(i, 91) - .5f) * cell) / 16 * 1023, 0, 1023); }; k[i] = {sp(q(o[i].p.x)) << 2 | sp(q(o[i].p.y)) << 1 | sp(q(o[i].p.z)), i}; }
    std::sort(k.begin(), k.end()); std::vector<At> n(N); for (int i = 0; i < N; i++) n[i] = at[k[i].second]; at.swap(n);
  }
};
