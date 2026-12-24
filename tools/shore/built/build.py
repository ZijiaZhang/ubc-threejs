"""Builds every built thing of the shore and writes public/shore/built.

    python tools/shore/built/build.py [--only trail6,towers,...] [--nolight] [--reuse]

Order: lines.py (stair courses) -> this -> tools/shore/load/merge.py. Shapes come from the places below, light from tools/shore/ground/trace.py."""
import argparse,importlib
from world import *
import parts2
from parts2 import PARTS
ALL=['trail6','stairs_north','towers','rubble','acadia','spanish','sea']
if __name__=='__main__':
    A=argparse.ArgumentParser(); A.add_argument('--only',default=''); A.add_argument('--nolight',action='store_true'); A.add_argument('--reuse',action='store_true',help='keep the light of points that did not move'); A.add_argument('--noocc',action='store_true'); a=A.parse_args(); t0=time.perf_counter(); w=World()
    for n in (a.only.split(',') if a.only else ALL):
        if not os.path.exists(os.path.dirname(os.path.abspath(__file__))+'/'+n+'.py'): print('no',n); continue
        k=len(w.pieces),len(w.rows.r),len(w.walk); importlib.import_module(n).build(w); print(n,'pieces',len(w.pieces)-k[0],'rows',len(w.rows.r)-k[1],'walk',len(w.walk)-k[2],'near tris',sum(q['near'].tris for q in w.pieces[k[0]:] if q['near']),'far tris',sum(q['far'].tris for q in w.pieces[k[0]:] if q['far']),'%.1fs'%(time.perf_counter()-t0),flush=True)
    from stairs import points; points(SCR+'/course-points.json')
    from pack import pack
    pack(w,PARTS,light=not a.nolight,occ=not a.noocc,reuse=a.reuse)
