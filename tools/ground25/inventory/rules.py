"""What an object is, from its name (3,507 names of the export).

 plant   leaves, blades, litter, low planting: every small piece goes by itself
 vine    the same on a wall of a building: stays where it hangs
 water   surfaces, jets and spray: with the basin they lie in
 stone   paving, kerbs, steps, walls, planters, soil: flat parts follow the ground, the rest are structures
 thing   furniture, lamps, signs, rails: stands on the ground or on something else

The name is only the first word: height, contact and place decide in the end (groups.py)."""
import re

# Names that a word would put in the wrong place
OWN = [
    (r'^Later \|', 'thing'),
    (r'^(BIOL \| Climbing|.* \| Climbing vines|CIRS \| Old vine|HARV|OAB \| Main Mall|Scarfe \| Ivy|ChemPhys \| East Mall ivy|Nine court \| North return|EDC \| Courtyard vines|EDC \| Vine cables)', 'vine'),
    (r'^MAT[HX] \| Splashback|^OASW|^ROSE \||^UCEN \||^Scarfe lane \| Virginia|^BRC \| (Ivy|Shrub masses)|^Forward \| Virginia|^HPWK \| Maple and ivy', 'vine'),
    (r'^CLCK|^LCR', 'thing'),
    (r'^(Turf|Planters|Ridges|Meadow|Alumni planting|Shrubs) \|', 'plant'),
    (r'^Maple court \| (Cherry|Magnolia|West maples|North maples|Salish)|^Ken Woods \| Football garden|^Museum gardens \| Approach bed|^Iona courtyard \| Court borders|^Carey grounds \| Woodland borders|^TRFH \| Layered beds|^Mundell Park \| Shore|^Vanier grounds \| Bed|wetland margins$|^Rose terraces \| Seaward border|^Exchange \| Roof garden|^Parterre \| (East|West) plaza roses|iris and rush', 'plant'),
    (r'^CCM \| (Garden|Recessed)|^Farm fields|^Greenway crops \| .*(fill|crops)|^UNA gardens \| .*(crops)|^Village \| (Garden|Branch)|^Totem Grove \| Bed|^Upper Plaza \| Low', 'plant'),
    (r'^(Library borders|Main beds \| (Angus clipped|Rounded)|Granite fines \| Turf|Stones \| Tufts|Buchanan approach \| Clipped)', 'plant'),
    (r'\| (Groundcover and tree|Planted bank|Fragrance bed|Rose borders)', 'plant'),
    (r'^Maps? ', 'thing'),
    (r'^Taylor \| (Chipped)|^Mundell Play \| Wood chips', 'stone'),
    (r'^HOSP \| UBC Hospital|^KPWK \| UBC Hospital|^LSCG \| (Life|Centre|.*Health)|^MEDY \| (UBC|Health)|^HSLN \| (#|\d+-WAY|STOP|Hospital Lane$)', 'thing'),
    (r'^Site \|', 'thing'), (r'^Site \| .*Ground', 'stone'),
    (r'^(Michael Smith|Mundell Park|Village stream|Scarfe stream|McCrae ponds|Nobel Park) \| .*(current|Pool|Pond$)', 'water'),
    (r'^Forward \| Site|^WestGate \| Planters|^Parkade \| North and south beds', 'stone'),
    (r'^Chancellor gardens \| (White|Summer)|^College gardens \| Lotus', 'plant'),
    (r'^Rose garden \| Bench', 'thing'),
    (r'^Granite fines \| Trail|^(Keevil|SHED) \| Rain garden|^Knoll \| (.*kitchen garden|Segmented)|^Southern \| Pole square|^Somerset \| (Drive|Fir trail)|^Ross Drive \| (Patch|Three stop)|^PARX \| Lane|^Ladha approach \| Saw|^ICCS \| Control|^West crossing \| Main|^Chan bank \| Three|^Lasserre \| Echo|^Terraces \| East Mall|^McCrae ponds \| Over|^Commons \| East timber|^Mundell Play \| Low', 'stone'),
    (r'^College gardens \| Koi|^Patient Park \| Water', 'water'),
    (r'^(Sidewalk|Paving|Entrance) \||^Field \| |^CHAN \| Street|^Terraces \| (Stepped seating|Route)|^Commons \| University Commons|^Carey grounds \| Route|^Western Parkway \| Grass|^CEME \| Approach', 'stone'),
]
WATER = r'\bjets?$|jet cores|droplets|\bspray$|centre spray|foam|cascades$|ripples|splash streaks|\bcurrent\b|(still|basin|reflecting) water|reflecting strip|water mirror|water levels|^surface$|\| Water$|^pool( \d+)?$|\bpond$|nozzles and water|reflected arcs'
PLANT = (r'leaf|leaves|hedge|shrub|sedge|fern|frond|foliage|litter|twig|underplant|understor|groundcover|evergreen|blossom|flower|bloom|blush|crops|\breed\b|\breeds?\b|lil(y|ies)|\brush(es)?\b|\biris\b'
         r'|verge\b|boxwood|\bbox\b|clipped|azalea|dogwood|fescue|tufts?\b|turf|clover|grass|\bmoss|lichen|needle|meadow|stems|stalks|\broses\b|sprays\b|annuals|vegetable|broadleaf|cedar tips|salal|camas|branch'
         r'|windblown|\broots\b|planting|hydrangeas|daylilies|crowns|\bpines\b|redbud|^cherry|^magnolia|maples\b|limbs|trunks|\bbark\b|mulch|dry tips|low drifts|\bivy\b|creeper|sprays|wisteria|crest|rushes|\bplants$')
NOT_PLANT = (r'curb|kerb|paving|pavers|paved|coping|grates|rail|wall|supports|surface|\bseam\b|stones?\b|panel|stakes|concrete|joint|soil|tree well|bench|seats?\b|boards|gravel|deck|channel|gate|lamp|light|marker|sign'
             r'|bed and soil|cycle|sleeve|bollard|artificial|posts?\b|hydrant|crates|stand|plaque|baskets|tables|soil seam|collars|trail|rolling|gritt|banner|cut through|slope|planter tops|tree basins|timber leaves|lawn channel|returns|logs|outcrops|litter b|timber|basket|cages|fence|covers|plaza')
STONE = (r'turf|playing surface|court markings|tennis surface|rubber surface|painted|lines\b|markings|chalk|linework|zebra|crosswalk|arrows|lettering|seams?\b|joint|\btar\b|asphalt|bitumen|repairs|flakes|worn'
         r'|paving|pavers?|paved|pavement|\bwalks?\b|walkway|\bpaths?\b|sidewalk|footway|apron|curb|kerb|\bsteps?\b|stair|flights?\b|landing|\bramp|tread|riser|\bwalls?\b|coping|capping|masonry|granite|ashlar|concrete'
         r'|terrace|planters?\b|plinth|\bdeck|platform|stones?\b|slab|hardscape|surfac|crossing|plaza|court\b|courtyard|forecourt|promenade|carriage|parking|gutter|channel|drain|cover|grate|grating|\blids?\b|inlet|manhole|gully'
         r'|edg(e|es|ing)\b|\brim\b|margin|border|bands?\b|brick|\bunit\b|flagstone|gravel|riprap|\brock|boulder|erratic|pebble|shingle|\bsill\b|soil|\bbeds?\b|threshold|\blane\b|mews|\broad\b|cairn|infield|diamond|track|chips|ribbon|panels?\b'
         r'|basin|ground|inlay|inlaid|tactile|warning|nosing|tide|doorstep|portico|veranda|vestibule|passages|\blinks\b|connections|\bpads?\b|collars|earth|returns|mound|bank|swale|shore|cheek|taper|wedge|laybys|stops\b|raised|ledges|circle|lawn|fill\b|sand\b|mortar|aggregate|chamfered|recessed retaining|raised loam|blocks|island|square|orchard$|pavilion|colonnade|aprons|slabs|connection|seat wall|retaining|spillway|weir|riverstone|colou?rs$|courses$|approach(es)?$|\broutes?\b|extension$|\bfan$|\bbond$|\bflags$|separator|grades$|footbridge|cut to grade|setts')
# Things although a word of stone is in them
THING = (r'\b(hand)?rails?\b|guard ?rail|railings?\b|bench|\bseat(s|ing)?\b(?!.*wall)|\btables?\b|chairs?\b|\blamps?\b|\blights?\b|lighting|lanterns?\b|globes?\b|bollards?\b|\bsigns?\b|signage|signpost|hydrant|\bracks?\b|\bcycles?\b|hoops?\b'
         r'|\bposts?\b|banners?\b|\bflags?\b|\bbins?\b|furniture|fixtures?\b|fittings?\b|cables?\b|\bpoles?\b|directory|kiosk|\bshelters?\b|\bmeters?\b|\bcarts?\b|bicycles?\b|\bbikes?\b|swings?\b|\bslides?\b|climb(er|ing)'
         r'|\bgoals?\b|\bnets?\b|fences?\b|\bgates?\b|guards?\b|markers?\b|plaque|hardware|bolts?\b|anchors?\b|monument|\bhelp\b|\bphone\b|\btowers?\b|\bstandards?\b|baskets?\b|\bbowls?\b|columns?\b|\bglass|canopy|\broof|truss|\bbeams?\b'
         r'|frames?\b|pergola|trellis|metalwork|brushed tubes|ironwork|masts?\b|sconce|\bdial|cedar and stone|collection')
OWN = [(re.compile(r), k) for r, k in OWN]
WATER, PLANT, NOT_PLANT, STONE, THING = (re.compile(r, re.I) for r in (WATER, PLANT, NOT_PLANT, STONE, THING))
STEPS = re.compile(r'step|stair|flight|landing|ramp|tread|riser|nosing|portico|veranda|threshold|entrance|entry|approach|exterior walks|apron|porch|passages|links|dock|platform|service', re.I)
LONG = re.compile(r'fence|rail|wire|cable|\bnet|mesh|kerb|curb|wall|suspension|barrier|rope|coping|edg|channel|gutter|ribbon|margin|border', re.I)


def nature(name):
    found = None
    for r, k in OWN:
        if r.search(name):
            found = k
    if found:
        return found
    own = name.split(' | ', 1)[-1]
    own = re.sub(r'\.\d+$', '', own)
    if WATER.search(own) and not re.search('grate|stop|rail', own):
        return 'water'
    if PLANT.search(own) and not NOT_PLANT.search(own):
        return 'plant'
    if STONE.search(own) and not THING.search(own):
        return 'stone'
    if STONE.search(own) and re.match(r'(site concrete|exterior walks|entrance|paving|approach paving|walk(?! light)|curb|kerb|cast kerb|segmented kerb|stone|concrete|granite|slab|service court|platforms|steps)', own, re.I):
        return 'stone'
    return 'thing'


if __name__ == '__main__':
    import collections
    from lib import *
    N = json.loads((OUT/'names.json').read_text(encoding='utf8'))
    C = collections.defaultdict(collections.OrderedDict)
    for n in N:
        k = re.sub(r'\d+', '#', re.sub(r'\.\d+$', '', n))
        C[nature(n)][k] = C[nature(n)].get(k, 0)+1
    sys.stdout.reconfigure(encoding='utf8')
    for k, v in C.items():
        print('=====', k, len(v), sum(v.values()))
        if len(sys.argv) < 2 or k in sys.argv[1:]:
            print('; '.join(v))
