"""What lies where on the shore, from the two studies (beach.json of west and north). Web metres."""
from lib import *
EDGE=SHORE.parent/'edge/beach'
WEST=json.load(open(EDGE/'west/beach.json')); NORTH=json.load(open(EDGE/'north/beach.json')); NZ=NORTH['zones']
STAIRS=json.load(open(SHORE/'d/stair-ground.json')) if (SHORE/'d/stair-ground.json').exists() else {}
wz={z['id']:z for z in WEST['zones']}; wb={b['id']:b for b in WEST['built']}
def nb(name): return next(b for b in NORTH['built'] if b['name']==name)
def nz(*idx): return [NZ[i]['poly'] for i in idx]
# The slide seen today, on our heights. The survey of 2016 had less bare ground.
FACE=[(-727,66),(-719,72),(-712,82),(-703,90),(-694,99),(-689,107),(-692,113),(-698,117),(-705,121),(-703,131),(-706,140),(-717,150),(-728,161),(-733,160),(-732,140),(-731,128),(-725,108),(-724,88)]
SCARS=[(*s['at'],*s['size']) for s in WEST['cliff']['scars']]+[(-692,225,16,16)]
# Trail heads, where the shore takes over the old campus ground: centre, reach, lines (point and normal) beyond which it stops, old kinds to take
# (0-5 grass, 1 6 mulch, 10 gravel, 12 brick pavement, 17 slabs, 20 curbs).
HEADS={'trail3':(-50,-532,44,((-29.5,-540,1,0),),(0,1,2,20)),'trail4':(-534,-212,42,((0,-243,0,-1),),(0,1,2,5,10,17,20)),'trail6':(-404,388,40,((-398,380,.604,-.797),(-370,407.7,.85,-.53)),(0,1,2)),'trail7':(222,1594,38,((225.5,1586.5,.81,-.58),),(0,1,2))}
# Paths of grit through these heads where the campus had paving: line, width. They follow what one sees between the trees from above.
# Places of the treads where a triangle between two legs of a stair would rise over the lower one: a corner is set there.
TREADS=[(-628.38,-218.15),(-628.56,-218.25),(-628.80,-218.42),(-625.59,-219.05),(-147.84,-640.59),(-148.09,-641.03),(-215.52,-737.31),(-215.91,-737.62),(175.91,1663.92),(175.0,1664.17),(174.0,1664.44),(177.3,1665.2),(200.96,1637.65),(-402.7,384.83)]
GRIT=[([(-537,-243.5),(-539.4,-238),(-535.5,-223),(-529.6,-205.5),(-522.6,-195.8),(-513,-187),(-503,-177)],1.9),([(-529.2,-207),(-528.6,-218),(-526.3,-224.4),(-520.6,-229.2),(-510.6,-232.8)],1.5)]
# Open grit in front of the top of Trail 6 where people gather: middle, along the road, half length, half depth.
YARD=((-402.4,385.0),(.797,.604),10.5,3.0)
