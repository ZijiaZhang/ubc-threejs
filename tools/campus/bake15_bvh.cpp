// Binned SAH BVH2 for the frozen campus, built on a few CPU threads. Children boxes live in the parent.
#include <algorithm>
#include <atomic>
#include <cfloat>
#include <cstdint>
#include <cstring>
#include <thread>
#include <vector>
struct Box { float lo[3], hi[3];
  void clear() { for (int k=0;k<3;k++) { lo[k]=FLT_MAX; hi[k]=-FLT_MAX; } }
  void add(const Box&b) { for (int k=0;k<3;k++) { lo[k]=std::min(lo[k],b.lo[k]); hi[k]=std::max(hi[k],b.hi[k]); } }
  void point(const float*p) { for (int k=0;k<3;k++) { lo[k]=std::min(lo[k],p[k]); hi[k]=std::max(hi[k],p[k]); } }
  float area() const { float x=hi[0]-lo[0],y=hi[1]-lo[1],z=hi[2]-lo[2]; return x<0?0:x*y+y*z+z*x; } };
struct Ref { Box b; int32_t id; };
struct Node { float x[4], y[4], z[4]; int32_t c[2]; int32_t pad[2]; };   // per axis: c0.lo c0.hi c1.lo c1.hi
static const int BINS=32, LEAF=4, DEEP=44;
static Ref* refs; static Node* nodes; static int64_t capacity; static std::atomic<int64_t> top; static std::atomic<int> failed, deepest;
struct Alloc { int64_t at=0,end=0; int32_t get() { if (at==end) { at=top.fetch_add(1024); end=at+1024; if (end>capacity) { failed=1; at=0; end=1024; } } return int32_t(at++); } };
struct Bin { Box b; int64_t n; };
struct Range { int64_t b,e; Box box,cen; int depth; int32_t parent; int side; };
static inline void centre(const Ref&r,float*c) { for (int k=0;k<3;k++) c[k]=.5f*(r.b.lo[k]+r.b.hi[k]); }
static void fill(const Range&r,int64_t b,int64_t e,const float*s,Bin (*bins)[BINS]) {
  for (int k=0;k<3;k++) for (int i=0;i<BINS;i++) { bins[k][i].b.clear(); bins[k][i].n=0; }
  for (int64_t i=b;i<e;i++) { float c[3]; centre(refs[i],c); for (int k=0;k<3;k++) { int j=std::min(BINS-1,std::max(0,int((c[k]-r.cen.lo[k])*s[k]))); bins[k][j].b.add(refs[i].b); bins[k][j].n++; } }
}
// Returns false when the range should be a leaf. Otherwise partitions it and fills l and r.
static bool split(const Range&r,Range&L,Range&R,int threads) {
  int64_t n=r.e-r.b; if (n<=1) return false;
  float s[3]; for (int k=0;k<3;k++) { float w=r.cen.hi[k]-r.cen.lo[k]; s[k]=w>1e-9f?BINS/w*.99999f:0; }
  int axis=-1,cut=0; float best=FLT_MAX;
  if (r.depth<DEEP && (s[0]>0||s[1]>0||s[2]>0)) {
    Bin bins[3][BINS];
    if (threads>1 && n>2000000) {
      std::vector<Bin> all(size_t(threads)*3*BINS); std::vector<std::thread> t;
      for (int i=0;i<threads;i++) t.emplace_back([&,i]{ fill(r,r.b+n*i/threads,r.b+n*(i+1)/threads,s,(Bin(*)[BINS])&all[size_t(i)*3*BINS]); });
      for (auto&x:t) x.join();
      memcpy(bins,all.data(),sizeof bins);
      for (int i=1;i<threads;i++) for (int k=0;k<3;k++) for (int j=0;j<BINS;j++) { Bin&q=all[size_t(i)*3*BINS+k*BINS+j]; bins[k][j].b.add(q.b); bins[k][j].n+=q.n; }
    } else fill(r,r.b,r.e,s,bins);
    for (int k=0;k<3;k++) { if (!(s[k]>0)) continue;
      float right[BINS]; Box a; a.clear(); int64_t m=0;
      for (int j=BINS-1;j>0;j--) { a.add(bins[k][j].b); m+=bins[k][j].n; right[j]=m?a.area()*m:FLT_MAX; }
      a.clear(); m=0;
      for (int j=1;j<BINS;j++) { a.add(bins[k][j-1].b); m+=bins[k][j-1].n; if (!m||right[j]==FLT_MAX) continue; float c=a.area()*m+right[j]; if (c<best) { best=c; axis=k; cut=j; } }
    }
    if (n<=LEAF && (axis<0 || best+1.1f*r.box.area()>=r.box.area()*n)) return false;
  } else if (n<=LEAF) return false;
  int64_t mid;
  if (axis>=0) {
    float lo=r.cen.lo[axis],q=s[axis];
    mid=std::partition(refs+r.b,refs+r.e,[&](const Ref&f){ float c=.5f*(f.b.lo[axis]+f.b.hi[axis]); return std::min(BINS-1,std::max(0,int((c-lo)*q)))<cut; })-refs;
  } else {            // identical centres, or a chain too deep for the GPU stack: balanced split
    int k=0; for (int j=1;j<3;j++) if (r.cen.hi[j]-r.cen.lo[j]>r.cen.hi[k]-r.cen.lo[k]) k=j;
    mid=r.b+n/2; std::nth_element(refs+r.b,refs+mid,refs+r.e,[&](const Ref&a,const Ref&b){ return a.b.lo[k]+a.b.hi[k]<b.b.lo[k]+b.b.hi[k]; });
  }
  if (mid==r.b||mid==r.e) mid=r.b+n/2;
  auto bound=[](Range&q){ q.box.clear(); q.cen.clear(); float c[3]; for (int64_t i=q.b;i<q.e;i++) { q.box.add(refs[i].b); centre(refs[i],c); q.cen.point(c); } };
  L.b=r.b; L.e=mid; R.b=mid; R.e=r.e; L.depth=R.depth=r.depth+1; L.side=0; R.side=1;
  if (threads>1 && n>2000000) { std::thread t([&]{bound(L);}); bound(R); t.join(); } else { bound(L); bound(R); }
  return true;
}
static void link(const Range&r,int32_t code) {
  if (r.parent<0) return; Node&p=nodes[r.parent]; p.c[r.side]=code; int o=2*r.side;
  p.x[o]=r.box.lo[0]; p.x[o+1]=r.box.hi[0]; p.y[o]=r.box.lo[1]; p.y[o+1]=r.box.hi[1]; p.z[o]=r.box.lo[2]; p.z[o+1]=r.box.hi[2];
}
static void leaf(const Range&r) { link(r,~int32_t((r.b<<3)|(r.e-r.b-1))); int d=deepest; while (r.depth>d && !deepest.compare_exchange_weak(d,r.depth)); }
static void subtree(Range r,Alloc&a) {
  std::vector<Range> todo{r};
  while (!todo.empty() && !failed) { Range q=todo.back(); todo.pop_back(); Range L,R;
    if (!split(q,L,R,1)) { leaf(q); continue; }
    int32_t i=a.get(); link(q,i); L.parent=R.parent=i; todo.push_back(R); todo.push_back(L); }
}
extern "C" int64_t build(const float*xyz,const int32_t*f,int64_t n,const uint32_t*colour,const uint32_t*thin,Node*out,int64_t cap,float*tris,int threads,int*depth) {
  std::vector<Ref> store((size_t)n); refs=store.data(); nodes=out; capacity=cap; top=1024; failed=0; deepest=0;
  auto each=[&](auto fn){ std::vector<std::thread> t; for (int i=0;i<threads;i++) t.emplace_back([&,i]{ fn(n*i/threads,n*(i+1)/threads,i); }); for (auto&x:t) x.join(); };
  std::vector<Range> part(threads);
  each([&](int64_t b,int64_t e,int w){ Range&p=part[w]; p.box.clear(); p.cen.clear(); float c[3];
    for (int64_t i=b;i<e;i++) { Ref&r=refs[i]; r.b.clear(); for (int j=0;j<3;j++) r.b.point(xyz+3*(int64_t)f[3*i+j]); r.id=(int32_t)i; p.box.add(r.b); centre(r,c); p.cen.point(c); } });
  Range root=part[0]; for (int i=1;i<threads;i++) { root.box.add(part[i].box); root.cen.add(part[i].cen); }
  root.b=0; root.e=n; root.depth=0; root.parent=-1; root.side=0;
  int32_t next=0; std::vector<Range> open{root},jobs;       // node 0 is the root
  while (!open.empty()) { std::pop_heap(open.begin(),open.end(),[](const Range&a,const Range&b){return a.e-a.b<b.e-b.b;}); Range q=open.back(); open.pop_back();
    if (q.e-q.b<400000 || next>=1000) { jobs.push_back(q); continue; }
    Range L,R; split(q,L,R,threads); int32_t i=next++; link(q,i); L.parent=R.parent=i;
    for (Range*p:{&L,&R}) { open.push_back(*p); std::push_heap(open.begin(),open.end(),[](const Range&a,const Range&b){return a.e-a.b<b.e-b.b;}); } }
  std::sort(jobs.begin(),jobs.end(),[](const Range&a,const Range&b){return a.e-a.b>b.e-b.b;});
  std::atomic<size_t> job{0}; std::vector<std::thread> pool;
  for (int i=0;i<threads;i++) pool.emplace_back([&]{ Alloc a; for (size_t j;(j=job++)<jobs.size();) subtree(jobs[j],a); });
  for (auto&x:pool) x.join();
  if (failed) return -1;
  each([&](int64_t b,int64_t e,int){ for (int64_t i=b;i<e;i++) { int32_t id=refs[i].id; const float*p=xyz+3*(int64_t)f[3*(int64_t)id],*q=xyz+3*(int64_t)f[3*(int64_t)id+1],*r=xyz+3*(int64_t)f[3*(int64_t)id+2]; float*t=tris+12*i;
    for (int k=0;k<3;k++) { t[k]=p[k]; t[4+k]=q[k]-p[k]; t[8+k]=r[k]-p[k]; } memcpy(t+3,colour+id,4); memcpy(t+7,thin+id,4); memcpy(t+11,&id,4); } });
  *depth=deepest; return top;
}
