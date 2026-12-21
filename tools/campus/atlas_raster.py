"""Conservative rasterizer for virtual lightmap pages.

Coordinates are absolute atlas pixels. Return [row, column] arrays for the
640px core plus a one-pixel halo. Interior samples win over edge padding.
Only touched triangles are visited, and no full-size atlas is allocated.
The small C++ kernel builds once into test-results/atlas (g++ or clang++).
"""
import ctypes as ct
from functools import cache
import hashlib
import os
from pathlib import Path
import platform
import shutil
import subprocess
import tempfile

import numpy as np

PAGE = 640
SIZE = PAGE + 2
_BUILD = Path(__file__).resolve().parents[2] / 'test-results/atlas'

_SOURCE = r"""
#include <algorithm>
#include <cmath>
#include <cstdint>

namespace {
constexpr int N = 642;
constexpr double radius = 0.707106781187; // farthest texel centre of a cell

struct V {
    double x, y;
    V operator-(V p) const { return {x-p.x, y-p.y}; }
};
inline double dot(V a, V b) { return a.x*b.x + a.y*b.y; }
inline double cross(V a, V b) { return a.x*b.y - a.y*b.x; }
inline double clip(double x) { return std::max(0.,std::min(1.,x)); }

struct Edge {
    V a, d;
    double inv, reach;
    Edge(V a, V b): a(a), d(b-a) {
        double dd = dot(d,d);
        inv = dd ? 1./dd : 0.;
        reach = radius * std::sqrt(dd);
    }
    // Expand the row interval by intersecting this edge with a horizontal
    // band. Long, narrow slivers do not scan their entire bounding box.
    void span(double y, double &left, double &right) const {
        double y0 = y-radius-a.y, y1 = y+radius-a.y;
        if (y0 > std::max(0.,d.y) || y1 < std::min(0.,d.y)) return;
        double x0=a.x, x1=a.x+d.x;
        if (d.y != 0.) {
            x0=a.x+d.x*clip(y0/d.y);
            x1=a.x+d.x*clip(y1/d.y);
        }
        left=std::min(left,std::min(x0,x1));
        right=std::max(right,std::max(x0,x1));
    }
    double nearest(V p, double &t) const {
        V q=p-a;
        t=clip(dot(q,d)*inv);
        V v={q.x-t*d.x,q.y-t*d.y};
        return dot(v,v);
    }
};
}

#ifdef _WIN32
#define API __declspec(dllexport)
#else
#define API
#endif
extern "C" API int paint(const float *xyz, const float *uv, int n,
                         const int32_t *faces, const int32_t *ids, int count,
                         int originX, int originY, float *out, float *normals,
                         int32_t *charts, double *distance) {
    // Absolute sample coordinates give identical results in both page halos.
    const double x0=originX-.5, y0=originY-.5;
    for (int f=0; f<count; ++f) {
        const int32_t *ix=faces+3*f;
        if (ids[f]<=0 || unsigned(ix[0])>=unsigned(n) ||
            unsigned(ix[1])>=unsigned(n) || unsigned(ix[2])>=unsigned(n))
            return f+1;
        V q[3];
        for (int k=0;k<3;++k) {
            const float *v=uv+2*ix[k];
            if (!std::isfinite(v[0]) || !std::isfinite(v[1])) return f+1;
            q[k]={v[0],v[1]};
        }
        V a=q[0], b=q[1], c=q[2];
        double lo=std::min({a.x,b.x,c.x})-radius-x0;
        double hi=std::max({a.x,b.x,c.x})+radius-x0;
        double top=std::min({a.y,b.y,c.y})-radius-y0;
        double bottom=std::max({a.y,b.y,c.y})+radius-y0;
        if (lo>N-1 || hi<0 || top>N-1 || bottom<0) continue;

        const float *p=xyz+3*ix[0], *r=xyz+3*ix[1], *s=xyz+3*ix[2];
        double e[3],h[3];
        for (int k=0;k<3;++k) {
            e[k]=double(r[k])-p[k];
            h[k]=double(s[k])-p[k];
        }
        double nx=e[1]*h[2]-e[2]*h[1], ny=e[2]*h[0]-e[0]*h[2], nz=e[0]*h[1]-e[1]*h[0];
        double length=std::sqrt(nx*nx+ny*ny+nz*nz);
        if (!(length>0.) || !std::isfinite(length)) continue;
        float norm[3]={float(nx/length),float(ny/length),float(nz/length)};
        Edge ab(a,b),bc(b,c),ca(c,a);
        double det=cross(b-a,c-a), inv=det ? 1./det : 0.;
        double winding=det<0 ? -1. : 1.;
        bool collapsed=!ab.inv && !bc.inv;
        int xmin=int(std::ceil(std::max(0.,lo))), xmax=int(std::min(double(N-1),hi));
        int ymin=int(std::ceil(std::max(0.,top))), ymax=int(std::min(double(N-1),bottom));
        bool narrow=xmax-xmin>=12 && ymax-ymin>=4;
        for (int j=ymin;j<=ymax;++j) {
            double y=y0+j;
            int l=xmin, u=xmax;
            if (narrow) {
                double left=x0+N+1, right=x0-2;
                ab.span(y,left,right); bc.span(y,left,right); ca.span(y,left,right);
                if (left>right) continue;
                l=int(std::ceil(std::max(double(xmin),left-radius-x0-1.e-9)));
                u=int(std::floor(std::min(double(xmax),right+radius-x0+1.e-9)));
            }
            for (int i=l;i<=u;++i) {
                int index=j*N+i;
                if (distance[index]==0.) continue;
                V t={x0+i,y};
                double z=cross(ab.d,t-a)*winding;
                double x=cross(bc.d,t-b)*winding;
                double yb=cross(ca.d,t-c)*winding;
                if (z < -ab.reach || x < -bc.reach || yb < -ca.reach) continue;
                double w1,w2,d=0.;
                if (det && x>=0 && yb>=0 && z>=0) {
                    w1=yb*std::abs(inv);
                    w2=z*std::abs(inv);
                } else if (collapsed) {
                    // A valid world triangle can collapse during UV packing.
                    d=dot(t-a,t-a);
                    w1=w2=1./3.;
                } else {
                    // Orthogonal segment projections, including rounded
                    // corners. Never extrapolate a texel beyond a triangle.
                    double v1,v2,v3;
                    d=ab.nearest(t,v1);
                    w1=v1; w2=0.;
                    double db=bc.nearest(t,v2);
                    if (db<d) { d=db; w1=1.-v2; w2=v2; }
                    double dc=ca.nearest(t,v3);
                    if (dc<d) { d=dc; w1=0.; w2=1.-v3; }
                }
                if (d>0.500000000001 || d>=distance[index]) continue;
                distance[index]=d;
                charts[index]=ids[f];
                for (int k=0;k<3;++k) {
                    out[3*index+k]=float(p[k]+w1*e[k]+w2*h[k]);
                    normals[3*index+k]=norm[k];
                }
            }
        }
    }
    return 0;
}
extern "C" API void gaussian(const float *src, const int32_t *labels,
                             float *tmp, float *out) {
    float sky[5], rgb[5];
    for (int i=0;i<=4;++i) {
        sky[i]=float(std::exp(-double(i*i)/(2.*1.15*1.15)));
        rgb[i]=float(std::exp(-double(i*i)/(2.*1.75*1.75)));
    }
    for (int axis=0;axis<2;++axis) {
        const float *from=axis ? tmp : src;
        float *to=axis ? out : tmp;
        const int stride=axis ? N : 1;
        for (int y=0;y<N;++y) for (int x=0;x<N;++x) {
            int p=y*N+x, id=labels[p];
            if (!id) continue;
            int at=axis ? y : x;
            const float *center=from+10*p;
            float sum[10], ws=1.f, wr=1.f;
            for (int c=0;c<10;++c) sum[c]=center[c];
            for (int k=std::max(-4,-at);k<=std::min(4,N-1-at);++k) {
                int q=p+k*stride;
                if (!k || labels[q]!=id) continue;
                const float *tap=from+10*q;
                float s=sky[std::abs(k)], r=rgb[std::abs(k)];
                ws+=s;
                wr+=r;
                sum[0]+=tap[0]*s;
                for (int c=1;c<10;++c) sum[c]+=tap[c]*r;
            }
            float *v=to+10*p;
            v[0]=sum[0]/ws;
            float scale=1.f/wr;
            for (int c=1;c<10;++c) v[c]=sum[c]*scale;
        }
    }
}

extern "C" API void pad(const float *src, const int32_t *labels, float *out) {
    // Read only original samples. Never dilate from a previously padded texel.
    const int dx[]={0,-1,1,0,-1,1,-1,1,0,-2,2,0};
    const int dy[]={-1,0,0,1,-1,-1,1,1,-2,0,0,2};
    for (int y=0;y<N;++y) for (int x=0;x<N;++x) {
        int p=y*N+x;
        if (labels[p]) continue;
        for (int k=0;k<12;++k) {
            int xx=x+dx[k], yy=y+dy[k];
            if (unsigned(xx)>=N || unsigned(yy)>=N) continue;
            int q=yy*N+xx;
            if (!labels[q]) continue;
            for (int c=0;c<10;++c) out[10*p+c]=src[10*q+c];
            break;
        }
    }
}

"""


@cache
def _kernel():
    """Cache by source and platform. Concurrent workers can compile safely."""
    _BUILD.mkdir(parents=True, exist_ok=True)
    target = platform.system() + platform.machine() + str(ct.sizeof(ct.c_void_p))
    key = hashlib.sha256((_SOURCE+target).encode()).hexdigest()[:16]
    lib = _BUILD / ('raster-' + key + ('.dll' if os.name == 'nt' else '.so'))
    if not lib.is_file():
        cxx = os.environ.get('CXX') or shutil.which('g++') or shutil.which('clang++')
        if cxx is None:
            raise RuntimeError('Install g++ or clang++ to build the atlas rasterizer')
        with tempfile.TemporaryDirectory(dir=_BUILD) as tmp:
            out = Path(tmp) / lib.name
            args = [cxx, '-x', 'c++', '-std=c++14', '-O3', '-shared']
            args += ['-static'] if os.name == 'nt' else ['-fPIC']
            subprocess.run(args+['-', '-o', str(out)], input=_SOURCE.encode(), check=True)
            try:
                os.replace(out, lib)
            except PermissionError:
                if not lib.is_file():
                    raise
    native = ct.CDLL(str(lib))
    paint = native.paint
    ptr, integer = ct.c_void_p, ct.c_int
    paint.argtypes = [ptr, ptr, integer, ptr, ptr, integer, integer, integer,
                      ptr, ptr, ptr, ptr]
    paint.restype = integer
    native.gaussian.argtypes = [ptr, ptr, ptr, ptr]
    native.gaussian.restype = None
    native.pad.argtypes = [ptr, ptr, ptr]
    native.pad.restype = None
    return native


def rasterize(xyz, uv, faces, labels, page_x, page_y):
    """Return world positions, face normals and positive chart IDs (zero outside).

    At [j, i], sample (640*page_x+i-.5, 640*page_y+j-.5). Pass triangles
    overlapping the page and halo, including a 0.707107 px conservative margin.
    UVs may have either winding. Zero-area world triangles have no valid normal.
    """
    xyz = np.ascontiguousarray(xyz, np.float32)
    uv = np.ascontiguousarray(uv, np.float32)
    faces = np.ascontiguousarray(faces, np.int32)
    labels = np.ascontiguousarray(labels, np.int32)
    if xyz.ndim != 2 or xyz.shape[1] != 3 or uv.shape != (len(xyz), 2):
        raise ValueError('Expected xyz (N,3) and uv (N,2)')
    if faces.ndim != 2 or faces.shape[1] != 3 or labels.shape != (len(faces),):
        raise ValueError('Expected faces (M,3) and labels (M,)')
    points = np.zeros((SIZE, SIZE, 3), np.float32)
    normals = np.zeros_like(points)
    charts = np.zeros((SIZE, SIZE), np.int32)
    if len(faces):
        distance = np.full(charts.shape, np.inf, np.float64)
        bad = _kernel().paint(xyz.ctypes.data, uv.ctypes.data, len(xyz),
                              faces.ctypes.data, labels.ctypes.data, len(faces),
                              int(page_x)*PAGE, int(page_y)*PAGE,
                              points.ctypes.data, normals.ctypes.data,
                              charts.ctypes.data, distance.ctypes.data)
        if bad:
            raise ValueError(f'Invalid indices, chart ID or UV coordinates at face {bad-1}')
    return points, normals, charts


def _filter_inputs(values, labels):
    v = np.ascontiguousarray(values, np.float32)
    ids = np.ascontiguousarray(labels, np.int32)
    if v.shape != (SIZE, SIZE, 10) or ids.shape != (SIZE, SIZE):
        raise ValueError('Expected values (642,642,10) and labels (642,642)')
    return v, ids


def smooth(values, labels):
    """Two normalized 9-tap passes, restricted to the center chart.

    Sigma is 1.15 px for sky (channel zero), 1.75 px for the three RGB sets.
    The returned array has unoccupied pixels zeroed, ready for gutter padding.
    """
    v, ids = _filter_inputs(values, labels)
    tmp = np.empty_like(v)
    result = np.zeros_like(v)
    _kernel().gaussian(v.ctypes.data, ids.ctypes.data, tmp.ctypes.data, result.ctypes.data)
    return result


def dilate(values, labels):
    """Copy the nearest valid texel into empty space up to 2 px away.

    The metric is Euclidean. The labels and input values stay unchanged.
    """
    v, ids = _filter_inputs(values, labels)
    result = v.copy()
    _kernel().pad(v.ctypes.data, ids.ctypes.data, result.ctypes.data)
    return result
