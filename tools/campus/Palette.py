"""Small sRGB swatches for the building viewer. Never evaluates image data."""
import re


_GLASS = re.compile(
    r'\b(?:aquaglass|glass|glazing|glazed|frit|fritted|windows?|panes?|frosted|'
    r'reflections?|reflected|skylights?|rooflights?|clerestory|vision|low e|'
    r'tinted|vitreous|mirrored|lites?|curtainwall|translucent)\b')
_FRAME = re.compile(
    r'\b(?:profiles?|frames?|mullions?|bars?|sills?|gaskets?|seals?|'
    r'transoms?|handles?|beads?|cames?|channels?|trim|rails?|hinges?)\b')
_ROOF = re.compile(r'\b(?:roof(?:s|ing)?|roofscape|membrane|bitumen|shingles?|slate|tar|epdm)\b')
_STONE = re.compile(
    r'\b(?:ashlar|masonry|bricks?|brickwork|terracotta|terra cotta|clinker|'
    r'stone|stonework|limestone|sandstone|granite|basalt|quartzite|'
    r'rubble|mortar|flemish|coursed|kiln|hearth|russet|travertine)\b')
_WOOD = re.compile(
    r'\b(?:wood|wooden|woodgrain|woodwork|oak|cedar|timber|teak|walnut|'
    r'glulam|plywood|fir|pine|maple|hardwood|mahogany|lamellas|bamboo)\b')
_METAL = re.compile(
    r'\b(?:metals?|metallic|steel|pewter|zinc|alumini?um|aluminum|iron|'
    r'galvani[sz]ed|inox|anodi[sz]ed|silver|alloy|nickel|copper|brass|bronze|'
    r'chrome|lead|flashed|flashing|mullions?|gutters?|patina|tin)\b')

# Local swatches for the large textured landmarks. Their node trees apply
# colour variation after the linked Principled base colour.
_OVERRIDES = {
    'iblc | ashlar': (.516, .476, .413, 4),
    'iblc | granite': (.563, .531, .482, 4),
    'iblc | stone': (.672, .637, .571, 4),
    'iblc | porcelain': (.700, .692, .650, 0),
    'iblc | spandrel': (.188, .245, .280, 1),
    'clck | rain-washed concrete': (.587, .569, .525, 0),
    'garden | dial': (.821, .809, .749, 0),
    'context | roof': (.492, .492, .476, 3),
    # Single granite stones. By their names two of them were metal and the
    # others smooth concrete.
    'iblc west | quartz grey': (0.625, 0.609, 0.579, 12),
    'iblc west | silver': (0.664, 0.647, 0.615, 12),
    'iblc west | warm grey': (0.645, 0.624, 0.582, 12),
    'iblc west | iron rich': (0.469, 0.434, 0.385, 12),
    'iblc west | weathered': (0.568, 0.559, 0.524, 12),
    'iblc west | cut edge': (0.694, 0.677, 0.644, 13),
}


def _default(c):
    # Blender's untouched material swatch and default Principled socket.
    return all(abs(x - .8) < .0001 for x in c)


def _linked_tint(base, fallback):
    # Garden_Materials.finish uses .21 * tint as its nominal linear albedo.
    # Survey copies change the Multiply node and keep the donor's swatch.
    # Follow only the diffuse branch. Skip varying weather and dirt masks.
    gain = [1., 1., 1.]
    socket = base
    for _ in range(12):
        if not socket.is_linked:
            break
        node = socket.links[0].from_node
        if node.type != 'MIX_RGB':
            break
        fac, source, tint = node.inputs[:3]
        if node.blend_type == 'MULTIPLY' and not fac.is_linked and not tint.is_linked:
            for i in range(3):
                gain[i] *= 1. + fac.default_value * (tint.default_value[i] - 1.)
            if source.is_linked and source.links[0].from_node.type == 'TEX_IMAGE':
                return tuple(.21 * x for x in gain)
        socket = source
    return fallback


def _source(mat):
    rgb = tuple(mat.diffuse_color[:3])
    metal = getattr(mat, 'metallic', 0.)
    transmission = 0.
    tree = getattr(mat, 'node_tree', None)
    if tree and getattr(mat, 'use_nodes', True):
        for node in tree.nodes:
            if node.type != 'BSDF_PRINCIPLED':
                continue
            base = node.inputs.get('Base Color')
            # UnitPaving wraps Shared wear on entrance stones. Both preserve
            # the original colour, including the upstream image and tint.
            while base and base.is_linked:
                source = base.links[0].from_node
                if source.type != 'GROUP' or not source.node_tree or not source.node_tree.name.startswith(
                        ('UBC | Shared wear', 'Paving | Individual stone and brick')):
                    break
                base = source.inputs['Color']
            if base:
                col = tuple(base.default_value[:3])
                # Image / weather groups often leave the input at Blender
                # grey. The material's diffuse colour is the authored tint.
                if _default(rgb) or (not base.is_linked and not _default(col)):
                    rgb = col
                if base.is_linked:
                    rgb = _linked_tint(base, rgb)
            m = node.inputs.get('Metallic')
            if m and not m.is_linked:
                metal = m.default_value
            tr = node.inputs.get('Transmission Weight') or node.inputs.get('Transmission')
            if tr and not tr.is_linked:
                transmission = tr.default_value
            break
    return rgb, metal, transmission


def _srgb(x):
    x = max(0., min(1., float(x)))
    return 12.92*x if x <= .0031308 else 1.055*x**(1/2.4)-.055


def _kind(name, finish, metallic, transmission):
    if name.startswith(('parallax |', 'iblc high | cast')):
        return 1
    if transmission > .25 or (_GLASS.search(finish) and not _FRAME.search(finish)):
        return 1
    if 'spandrel' in finish and 'precast' not in finish and 'concrete' not in finish:
        return 1
    if _ROOF.search(finish) or name.startswith(('academic roofs |', 'campus roofs |')):
        return 3
    if _WOOD.search(finish):
        return 5
    if _STONE.search(finish) and 'concrete' not in finish:
        return 4
    if _METAL.search(finish) or metallic >= .38:
        return 2
    return 0


def sample(mat):
    """Return (red, green, blue, shader class) for a Blender material slot."""
    if mat is None:
        return (.51, .50, .48, 0)
    name = re.sub(r'\.\d{3,}$', '', mat.name.strip().lower())
    if name in _OVERRIDES:
        return _OVERRIDES[name]
    finish = re.sub('[^a-z]+', ' ', name.rsplit('|', 1)[-1]).strip()
    linear, metal, tr = _source(mat)
    if name in ('kaiser | white concrete paint', 'kaiser | red concrete paint'):
        # The Engineers' Cairn is painted off-white and red. Keep the two
        # authored paint values distinct from the muted facade palette.
        return (*map(_srgb, linear), 4)
    kind = _kind(name, finish, metal, tr)
    if _default(linear):
        linear = ((.29,.27,.24), (.04,.08,.11), (.22,.23,.23),
                  (.19,.18,.17), (.24,.175,.125), (.23,.12,.061))[kind]
    rgb = tuple(map(_srgb, linear))
    if kind == 1:
        # Differentiate blinds and glazing families while keeping a dark
        # blue-grey base for the viewer's own sky and reflection pass.
        idx = re.search(r'(\d+)$', name)
        shift = (-.022,.006,.030,-.034,.041,.013)[int(idx[1]) % 6] if idx else 0.
        if 'frit' in finish or 'frosted' in finish:
            shift += .054
        out = tuple(base + shift + .32 * min(.56, c)
                    for base,c in zip((.126,.202,.251), rgb))
        if name.startswith('audain | frit'):
            # Narrow coloured strips retain their identity beside the blue
            # vision panels on the Audain Art Centre.
            out = tuple(.62*c + .25*b for c,b in zip(rgb,out))
        return (*out, 1)
    # Soft shoulder by peak channel keeps warm brick and wood saturated.
    # Roof values leave extra headroom for near-normal sunlight at midday.
    peak = max(rgb)
    knee = (.55,.4,.53,.435,.55,.54)[kind]
    shoulder = (.205,.1,.208,.165,.211,.197)[kind]
    if peak > knee:
        d = peak - knee
        scale = (knee + shoulder*d/(d+shoulder)) / peak
        rgb = tuple(x*scale for x in rgb)
    return (*rgb, kind)
