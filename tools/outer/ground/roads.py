"""All streets with a surface or curbs of ours: those of the homes (tools/outer/edges/streets.py), those of the village, whose
asphalt the page has with the right bends but often too narrow, and the east curb of Wesbrook Mall, whose road is the campus's own.

VILLAGE: numbers of roads in places.json, half asphalt in metres."""
import json, os, sys
import numpy as np, shapely
HERE=os.path.dirname(os.path.abspath(__file__)).replace('\\','/'); sys.path[:0]=[HERE+'/../edges']
import streets
from streets import Line, STREETS, places
from folders import OUTER
VILLAGE={'university_n':([619,596,528,484,445],4.05),'university_s':([455,486,530,592,609,627],4.05),'toronto':([534,574,629,655],4.0),'dalhousie':([510,542],3.8),
 'western_pkwy_s':([485,509],4.4),'allison_s':([529,541,559],3.8),'kings':([560],3.8),'acadia_e':([603,602],3.8),'acadia_w':([628],3.8)}
RISE=3.                                                    # width of the raised grass and walk behind a curb of the village
MALL='wesbrook_mall'
HALF={**{n:h for n,(i,h) in STREETS.items()},**{n:h for n,(i,h) in VILLAGE.items()},MALL:1.}
def lines():
    L={**streets.lines(),**{n:Line(streets.join(i)) for n,(i,h) in VILLAGE.items()}}
    f=np.array(next(q['face'] for q in json.load(open(OUTER+'/parts/edges/fronts.json'))['fronts'] if q['street']==MALL)); f=f[(f[:,1]>-640)&(f[:,1]<-150)][::-1]   # northwards, the curb to the right
    d=np.gradient(f,axis=0); d/=np.hypot(*d.T)[:,None]; L[MALL]=Line(f+np.stack([d[:,1],-d[:,0]],1)*(HALF[MALL]-.02)); return L
# The three divided roads beyond the homes keep the asphalt of the page: numbers in places.json of one carriageway after the other
BIG={'chancellor':[[539,564,638],[640,570,537]],'loop':[[536,547,571],[546]],'w16':[[712,802,836],[718,814,837]],'marine':[[399,617,770,842],[467,623,724,746,777,838,844]],'university':[[686],[693]],'shore':[[432]]}
def big(name): return [streets.join(i) for i in BIG[name]]
PALE=(536,547,571,546,565,639,641,648,649,631,687,535,538,374,440)            # small roads between them, as old and grey as they are
def pale():
    "all asphalt of the page that the map of lawns makes grey"
    return shapely.union_all([shapely.LineString(l) for n in BIG for l in big(n)]+[shapely.LineString(np.array(places['roads'][i],float)[:,:2]) for i in PALE])
SHORE=5.5                                                  # NW Marine Drive below the woods: grey as well, but its map is only as wide as the road
def verges(names=('w16','marine')):
    "lines of the big roads as whole metres; those south of the map of lawns go into the manifest"
    return [[int(round(v)) for p in shapely.LineString(l).simplify(1.5).coords for v in p] for n in names for l in big(n)]
