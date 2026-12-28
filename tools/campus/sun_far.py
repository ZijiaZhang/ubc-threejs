"""Prepared sun shadows for everything beyond the live shadow map, one map per period.

    python -B sun_far.py --scene <folder of bake15_scene.py> --ground <its shown.f32> --work <scratch> [--only sun]

The sun stands still in each period. A map looks at the campus from the sun, and each
texel is one ray of its light. It holds the height above the sea at which that ray ends:
whatever lies lower on the same ray is in the shade (src/gpu-sun-far.js). A height needs
eight bits where a depth would need sixteen, and level ground and flat roofs have the
same height all along a texel, so they get no stripes however low the sun stands.

What casts: buildings, props and small things, the leaves of the big oaks, a plain crown
for every other tree, and slopes of the ground. Whatever is lower than LOW above the ground is left out. The height is
taken a little below the surface that the ray meets (half way to the ground at most),
because the far models are not the near ones, and for a crown where the ray leaves it, so
that no tree lies in its own shade: its picture stands in the middle of the crown.

Writes finishes/sun-far/{sun,gold}[-small].bin (rows of texels, gzip) and index.json. Takes about two minutes.
"""
import argparse
import ctypes as ct
import gzip
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

sys.dont_write_bytecode = True
os.environ['OPENBLAS_NUM_THREADS'] = os.environ['OMP_NUM_THREADS'] = '1'
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
BOX = (-560, -670, 1960, 2660)          # x and z of the campus with all its buildings and trees
FLOOR, STEP = 30, .5                    # height of code 0 and metres per code
WIDTH = 6144
ROWS = dict(sun=3072, gold=2048)
CAP = dict(sun=1.3, gold=.7)            # metres of height below the surface
FINE = 3                                # samples along each side of a texel
LOW = .7
CELL = .5                               # of the ground's heights
OPEN = .22                              # share of a crown that lets the light through

SOURCE = r'''
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
typedef int64_t I;
struct Map { double u[3], v[3], u0, v0, su, sv; I w, h; };
struct Ground { double x0, z0, cell; I w, h; const float* y;
  float at(double x,double z) const { I i=I((x-x0)/cell), j=I((z-z0)/cell); return i<0||j<0||i>=w||j>=h ? -1e9f : y[j*w+i]; } };
static inline double dot(const double*a,const double*b) { return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]; }
// The highest point of each ray on the triangle, if `keep` wants it
template<class K> static void draw(const Map&m,const double (*p)[3],K keep) {
  double a[3],b[3];
  for (int i=0;i<3;i++) { a[i]=(dot(p[i],m.u)-m.u0)*m.su-.5; b[i]=(dot(p[i],m.v)-m.v0)*m.sv-.5; }
  I i0=std::max<I>(0,I(std::ceil(std::min({a[0],a[1],a[2]})))), i1=std::min<I>(m.w-1,I(std::floor(std::max({a[0],a[1],a[2]}))));
  I j0=std::max<I>(0,I(std::ceil(std::min({b[0],b[1],b[2]})))), j1=std::min<I>(m.h-1,I(std::floor(std::max({b[0],b[1],b[2]}))));
  if (i0>i1||j0>j1) return;
  double d=(a[1]-a[0])*(b[2]-b[0])-(a[2]-a[0])*(b[1]-b[0]); if (std::fabs(d)<1e-12) return;
  for (I j=j0;j<=j1;j++) for (I i=i0;i<=i1;i++) {
    double s=((i-a[0])*(b[2]-b[0])-(a[2]-a[0])*(j-b[0]))/d, t=((a[1]-a[0])*(j-b[0])-(i-a[0])*(b[1]-b[0]))/d;
    if (s<-1e-9||t<-1e-9||s+t>1+1e-9) continue;
    double q[3]; for (int k=0;k<3;k++) q[k]=p[0][k]+s*(p[1][k]-p[0][k])+t*(p[2][k]-p[0][k]);
    keep(j*m.w+i,q);
  }
}
extern "C" {
__declspec(dllexport) void heights(const float*t,I n,double x0,double z0,double cell,I w,I h,float*out) {
  Map m={{1,0,0},{0,0,1},x0,z0,1/cell,1/cell,w,h};
  for (I i=0;i<n;i++,t+=9) { double p[3][3]; for (int k=0;k<9;k++) p[k/3][k%3]=t[k];
    draw(m,p,[&](I at,const double*q){ if (q[1]>out[at]) out[at]=float(q[1]); }); }
}
// Slopes that turn away from the sun, two metres deeper
__declspec(dllexport) void slopes(const float*t,I n,const Map*m,const double*sun,double deep,float*out) {
  for (I i=0;i<n;i++,t+=9) { double p[3][3],e[3],f[3]; for (int k=0;k<9;k++) p[k/3][k%3]=t[k];
    for (int k=0;k<3;k++) { e[k]=p[1][k]-p[0][k]; f[k]=p[2][k]-p[0][k]; }
    double c[3]={e[1]*f[2]-e[2]*f[1],e[2]*f[0]-e[0]*f[2],e[0]*f[1]-e[1]*f[0]};
    if (dot(c,sun)*(c[1]<0?-1:1)>=0) continue;
    for (auto&q:p) q[1]-=deep;
    draw(*m,p,[&](I at,const double*q){ if (q[1]>out[at]) out[at]=float(q[1]); }); }
}
// Rows of twelve numbers as bake15_scene.py writes them: a corner and two edges
__declspec(dllexport) void things(const float*t,I n,const Map*m,const Ground*g,double low,double cap,double drop,float*solid,float*leaf) {
  for (I i=0;i<n;i++,t+=12) { uint32_t c; memcpy(&c,t+3,4);
    bool plant=c>>25&1; if (plant&&(c&0xffffff)==(83u|110u<<8|47u<<16)) continue;
    double p[3][3]; for (int k=0;k<3;k++) { p[0][k]=t[k]; p[1][k]=t[k]+double(t[4+k]); p[2][k]=t[k]+double(t[8+k]); }
    float*out=plant?leaf:solid; double most=plant?drop:cap;
    draw(*m,p,[&](I at,const double*q){ float y=g->at(q[0],q[2]); if (q[1]<y+low||y<-1e8f) return;
      float s=float(std::max(q[1]-most,(q[1]+y)/2)); if (s>out[at]) out[at]=s; }); }
}
// x, floor, z, height, width. The lower end of each ray inside the crown.
__declspec(dllexport) void crowns(const float*t,I n,const Map*m,const double*sun,float*out) {
  for (I i=0;i<n;i++,t+=5) { double c[3]={t[0],t[1]+t[3]*.665,t[2]}, r[3]={t[4]*.405,t[3]*.302,t[4]*.405}, big=std::max(r[0],r[1]);
    double a=(dot(c,m->u)-m->u0)*m->su, b=(dot(c,m->v)-m->v0)*m->sv;
    for (I y=std::max<I>(0,I(b-big*m->sv)-1);y<=std::min<I>(m->h-1,I(b+big*m->sv)+1);y++) for (I x=std::max<I>(0,I(a-big*m->su)-1);x<=std::min<I>(m->w-1,I(a+big*m->su)+1);x++) {
      double du=(x+.5-a)/m->su, dv=(y+.5-b)/m->sv, A=0,B=0,C=-1;
      for (int k=0;k<3;k++) { double o=(du*m->u[k]+dv*m->v[k])/r[k], d=sun[k]/r[k]; A+=d*d; B+=o*d; C+=o*o; }
      double D=B*B-A*C; if (D<=0) continue;
      double s=(-B-.8*std::sqrt(D))/A, q=c[1]+dv*m->v[1]+s*sun[1]; float&f=out[y*m->w+x]; if (q>f) f=float(q); } }
}
// A texel is shaded where at least half of its samples are
__declspec(dllexport) void reduce(const float*in,I w,I h,I n,float*out) {
  float v[64];
  for (I y=0;y<h;y++) for (I x=0;x<w;x++) { int k=0;
    for (I j=0;j<n;j++) { const float*r=in+((y*n+j)*w*n+x*n); for (I i=0;i<n;i++) if (r[i]>-1e8f) v[k++]=r[i]; }
    if (2*k<n*n) continue;
    std::nth_element(v,v+k/3,v+k); float&o=out[y*w+x]; if (v[k/3]>o) o=v[k/3]; }
}
}
'''


class Map(ct.Structure):
    _fields_ = [('u', ct.c_double*3), ('v', ct.c_double*3), ('u0', ct.c_double), ('v0', ct.c_double),
                ('su', ct.c_double), ('sv', ct.c_double), ('w', ct.c_int64), ('h', ct.c_int64)]


class Ground(ct.Structure):
    _fields_ = [('x0', ct.c_double), ('z0', ct.c_double), ('cell', ct.c_double), ('w', ct.c_int64), ('h', ct.c_int64), ('y', ct.c_void_p)]


def library(work):
    name = work/('sunfar-'+hashlib.sha256(SOURCE.encode()).hexdigest()[:12])
    if not name.with_suffix('.dll').exists():
        name.with_suffix('.cpp').write_text(SOURCE)
        subprocess.run(['g++', '-O3', '-std=c++17', '-shared', '-static', '-o', str(name.with_suffix('.dll')), str(name.with_suffix('.cpp'))], check=True)
    return ct.CDLL(str(name.with_suffix('.dll')))


ptr = lambda a: a.ctypes.data_as(ct.c_void_p)
I, D = ct.c_int64, ct.c_double


def trees(folder):
    """Root, height and width of every tree but the oaks of Main Mall, which the scene has with their leaves"""
    models = json.loads((folder/'cells/index.json').read_bytes())['models']
    rows = np.frombuffer(gzip.decompress((folder/'cells/trunks.bin').read_bytes()), 'u1').reshape(35, -1).T.copy()
    types, roots = rows[:, 4] & 127, rows[:, 5:17].copy().view('<f4')
    basis = rows[:, 17:35].copy().view('<i2').astype('f4')/2048
    other = types != 127
    h, w = (np.float32([m.get(k, d) for m in models]+[d]*(128-len(models)))[types[other]] for k, d in (('height', 19), ('width', 15)))
    return np.ascontiguousarray(np.column_stack((roots[other], h*np.abs(basis[other, 4]), w*np.hypot(basis[other, 0], basis[other, 6]))), 'f4')


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--scene', type=Path, required=True)
    p.add_argument('--ground', type=Path, required=True)
    p.add_argument('--work', type=Path, required=True)
    p.add_argument('--site', type=Path, default=ROOT)
    p.add_argument('--out', type=Path, default=ROOT/'public/finishes/sun-far')
    p.add_argument('--only')
    a = p.parse_args()
    t0 = time.perf_counter()
    log = lambda *q: print(round(time.perf_counter()-t0, 1), *q, flush=True)
    a.work.mkdir(parents=True, exist_ok=True)
    a.out.mkdir(parents=True, exist_ok=True)
    lib = library(a.work)
    land = np.fromfile(a.ground, '<f4')
    x0, z0, x1, z1 = BOX
    w, h = int((x1-x0)/CELL), int((z1-z0)/CELL)
    level = np.full((h, w), -1e9, 'f4')
    lib.heights(ptr(land), I(len(land)//9), D(x0), D(z0), D(CELL), I(w), I(h), ptr(level))
    ground = Ground(x0, z0, CELL, w, h, level.ctypes.data)
    log('Ground', (level > -1e8).mean())
    tris, crowns = np.load(a.scene/'tris.npy', mmap_mode='r'), trees(a.site/'public/trees')
    lights = json.loads((a.site/'public/finishes/gi.json').read_bytes())['lights']
    index = dict(floor=FLOOR, step=STEP, maps={}) if not a.only else json.loads((a.out/'index.json').read_bytes())
    for key in [a.only] if a.only else ROWS:
        az, el = np.radians(lights[key])
        sun = np.array([np.cos(az)*np.cos(el), np.sin(el), np.sin(az)*np.cos(el)])
        U, V = np.array([-np.sin(az), 0, np.cos(az)]), np.array([-np.cos(az)*np.sin(el), np.cos(el), -np.sin(az)*np.sin(el)])
        c = crowns[(crowns[:, 0] > x0) & (crowns[:, 0] < x1) & (crowns[:, 2] > z0) & (crowns[:, 2] < z1)]
        # The box of all that casts: trees stand wherever there are buildings
        pu = c[:, :3]@U
        u0, u1 = pu.min()-12, pu.max()+12
        low, high = c[:, :3].astype('f8'), c[:, :3]+[0, 1, 0]*c[:, 3:4]
        v0, v1 = (low@V).min()-4, (high@V).max()+60*np.cos(el)
        W, H = WIDTH, ROWS[key]
        made = lambda k: Map((D*3)(*U), (D*3)(*V), u0, v0, W*k/(u1-u0), H*k/(v1-v0), W*k, H*k)
        big, one = made(FINE), made(1)
        S = (D*3)(*sun)
        solid, leaf = (np.full((H*FINE, W*FINE), -1e9, 'f4') for _ in range(2))
        lib.slopes(ptr(land), I(len(land)//9), ct.byref(big), S, D(2), ptr(solid))
        log(key, 'slopes', (solid > -1e8).mean())
        for i in range(0, len(tris), 4000000):
            part = np.ascontiguousarray(tris[i:i+4000000])
            lib.things(ptr(part), I(len(part)), ct.byref(big), ct.byref(ground), D(LOW), D(CAP[key]), D(7*sun[1]), ptr(solid), ptr(leaf))
        log(key, 'things', (solid > -1e8).mean(), (leaf > -1e8).mean())
        shade, green = (np.full((H, W), -1e9, 'f4') for _ in range(2))
        lib.reduce(ptr(solid), I(W), I(H), I(FINE), ptr(shade))
        lib.reduce(ptr(leaf), I(W), I(H), I(FINE), ptr(shade))
        lib.crowns(ptr(c), I(len(c)), ct.byref(one), S, ptr(green))
        gaps = np.random.default_rng(7).random((H//2, W//2)) < OPEN
        green[gaps.repeat(2, 0).repeat(2, 1)] = -1e9
        shade = np.maximum(shade, green)
        np.save(a.work/(key+'.npy'), shade)
        code = np.where(shade > FLOOR, np.clip(np.round((shade-FLOOR)/STEP), 1, 255), 0).astype('u1')
        # Phones: every second texel each way, not a mean of heights that belong to different things
        for name, picture in ((key, code), (key+'-small', code[1::2, ::2])):
            file = a.out/(name+'.bin')
            file.write_bytes(gzip.compress(picture.tobytes(), 9, mtime=0))
            log(name, picture.shape, file.stat().st_size, 'bytes, shaded', round(float((picture > 0).mean()), 3))
        index['maps'][key] = dict(size=[W, H], u=[float(u0), float(u1)], v=[float(v0), float(v1)], sun=[round(float(q), 6) for q in lights[key]])
        log(key, 'texel', (u1-u0)/W, (v1-v0)/H)
    (a.out/'index.json').write_text(json.dumps(index, separators=(',', ':')))


if __name__ == '__main__':
    main()
