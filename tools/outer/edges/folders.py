"""Where things lie. OUTER: folder with parts/, S/outer by default; its neighbour edge/ holds the surveys."""
import os, sys
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); WEB=os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
OUTER=os.environ.get('OUTER',os.path.dirname(WEB)).replace('\\','/'); EDGE=os.environ.get('EDGE',os.path.dirname(OUTER)+'/edge').replace('\\','/')
PARTS=os.environ.get('EDGES_OUT',OUTER+'/parts/edges'); WORK=os.environ.get('EDGES_WORK',OUTER+'/f/work')
CAMPUS=os.environ.get('CAMPUS','D:/UBC/ubc-threejs')                      # a full copy of the site, with the terrain cells
for p in(WEB+'/tools/shore/load',WEB+'/tools/outer/load',EDGE+'/survey'):
    if p not in sys.path: sys.path.insert(0,p)
os.makedirs(WORK,exist_ok=True)
# The far versions are kept lean for phones; OUTER_FAR=full builds the fuller ones of before
THRIFT = os.environ.get('OUTER_FAR') != 'full'
