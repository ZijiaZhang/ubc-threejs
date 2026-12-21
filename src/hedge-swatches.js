// Exact exported sRGB + finish signatures (0xRRGGBBFF). The finish byte
// separates planting from similar paint, stone and lawn colours.
// Audit against the Blender export with tools/check-hedge-swatches.mjs.
// Mixed plant palettes still require a geometry check before sprouting.

// Clipped hedges, shrub masses and clustered foliage.
export const hedgeSwatches = new Set([
  0x40562A00, // ALSC | Groundcover 0
  0x56633400, // ALSC | Groundcover 1
  0x6D7E4A00, // ANSO, BKLW, BUCHC, CAREY, CHANC, COAST, FOLIO, LSK, MOAS, NW MARINE, OASW, STMK, STUDIOS, THEA, THEO, THSP, UCEN, VNR03, WESTPOINT | Plant 2
  0x5E6C4300, // ANSO, BKLW, BUCHC, CAREY, CHANC, COAST, FOLIO, LSK, MOAS, NW MARINE, OASW, ROSE, STMK, STUDIOS, THEA, THEO, THSP, UCEN, VNR03, WESTPOINT | Plant 1
  0x495F3400, // ANSO, BKLW, BUCHC, CAREY, CHANC, COAST, FOLIO, LSK, MOAS, NW MARINE, OASW, ROSE, STMK, STUDIOS, THEA, THEO, THSP, UCEN, VNR03, WESTPOINT | Plant 0
  0x6D773E08, // BALM, REGE, STRA, THAC1, WHM1 | Leaf tips
  0x3A4F2A08, // BIOC | Leaves 2
  0x69774008, // BIOC | Leaves 1
  0x4A603008, // BIOC | Leaves 0
  0x32461B08, // Biology | Foliage 1
  0x39603108, // BON1 | Foliage 0
  0x75854F08, // BON1 | Foliage 2
  0x58753808, // BON1 | Foliage 1
  0x79624208, // BON1 | Foliage 3
  0x2F421D08, // BRC | Ivy 0
  0x36562908, // BRC | Ivy 1
  0x304A1600, // CHAN | Creeper 0
  0x3E642600, // CHAN | Creeper 2
  0x485C2100, // CHAN | Creeper 1
  0x516E3400, // CCM | Garden 1
  0x6D753C00, // CCM | Garden 2
  0x4D613800, // CEHX, DMP, DMSC, PAPC | Low laurel
  0x364F2F08, // CEHX, DMP, DMSC, PAPC | Broad evergreens
  0x32522808, // Chancellor | Dense foliage
  0x4B731F08, // Cunningham link, Nest court, Scarfe approach | Foliage 1
  0x38582A08, // Cunningham link, Nest court, Scarfe approach | Foliage 0
  0x657F4608, // Cunningham link, Nest court, Scarfe approach | Foliage 3
  0x3A633708, // Cunningham link, Nest court, Scarfe approach | Foliage 2
  0x406B3A08, // DPAV | Hedge
  0x344D1E00, // Health | Groundcover 1
  0x3F5A2F00, // Health | Groundcover 2
  0x1F391800, // Health | Groundcover 0
  0x41623508, // FERC | Hedge 2
  0x32492408, // FERC | Hedge 1
  0x596E3908, // FERC | Hedge 3
  0x405E3300, // FNH | Laurel 2
  0x2E4C2600, // FNH | Laurel 1
  0x263E1D00, // FNH | Laurel 0
  0x37562308, // FOOT | Cedar spray 2
  0x3E602808, // FOOT | Cedar spray 3
  0x31512300, // GMCG | Laurel
  0x5E6A4000, // HARV | Lichen
  0x6B8D4505, // HPWK | Maple tips
  0x4F674408, // IHouse | Hedge
  0x233D1D05, // Ken Woods | Cedar shade
  0x23402400, // Ladha approach | Deep green
  0x405A2A08, // MCC1 | Salal
  0x32492608, // MCDN | Hedge 1
  0x42572C08, // MCDN | Hedge 2
  0x223A2108, // MEDC | Evergreen 0
  0x364A2808, // MEDC | Evergreen 1
  0x49663100, // MSL | Barberry 1
  0x6A7D3D00, // MSL | Barberry 2
  0x38532800, // MSL | Barberry 0
  0x313E1E00, // PANH | Shadow green
  0x24432400, // PPAV | Rhododendron
  0x47622308, // Parkade | Hedge 1
  0x304A1F08, // Parkade | Hedge 0
  0x425E280A, // Parterre | Updated boxwood, from Export_Boxwood.py
  0x3A552808, // Piper | Hedge
  0x54693608, // Piper | Hedge tips
  0x304D2600, // Planning | Boxwood 0
  0x3F602C00, // Planning | Boxwood 1
  0x3B542A08, // ROSE | Ivy
  0x41543D08, // SITK | Hedge
  0x5A694A00, // SITK | Boxwood tips
  0x4A6B3408, // STAO | Leaf 1
  0x35572B08, // STAO | Leaf 0
  0x65804008, // STAO | Leaf 2
  0x3C552808, // Sedgewick | Leaves1
  0x2C4A1E08, // Sedgewick | Leaves0
  0x33511E08, // TEF3 | Shaded leaves
  0x4C623708, // TRF09 | Foliage 2
  0x3D5A3908, // TRF09 | Foliage 0
  0x2E472D00, // TRF29 | Groundcover 0
  0x4A633A00, // TRF29 | Groundcover 1
  0x606B3100, // TRF29 | Groundcover 2
  0x4E6E4008, // TRFH | Leaf tips
  0x28513D00, // TRFH | Bottle green
  0x3C672A00, // Terraces | Wetland 2
  0x36502200, // Terraces | Wetland 0
  0x28463000, // Terraces | Wetland 3
  0x4E733F00, // Terraces | Wetland 4
  0x5C743000, // Terraces | Wetland 1
  0x3A522208, // VIST | Low evergreen
])

// Individual leaves, fronds, vines and sprays. No added geometry.
export const leafSwatches = new Set([
  0x67764500, // ALSC | Groundcover 2
  0x7D6E4900, // ALSC | Groundcover 3
  0x838D5E08, // West yards | Leaf 3
  0x5E795B08, // West yards | Leaf 2
  0x6E7F4708, // West yards | Leaf 1
  0x73803A00, // BERW, CCS1, CCS3, CCS6, CCSA | Young fronds
  0x58703C08, // BERW, CCS1, CCS3, CCS6, CCSA | Sword fern
  0x9B373008, // BIOC | Leaves 4
  0x81261608, // BIOC | Leaves 5
  0xA5412F08, // BIOC | Leaves 6
  0x76803D08, // Biology | Foliage 5
  0x4D5F2708, // Biology | Foliage 3
  0x3A541808, // Biology | Foliage 2
  0x5F743108, // Biology | Foliage 4
  0x7C713708, // Biology | Foliage 6
  0x526E3F08, // BRC | Ivy 2
  0x9C462C08, // BRC | Ivy 5
  0x6E784608, // BRC | Ivy 3
  0x83784208, // BRC | Ivy 4
  0x4E6A3900, // BRDF | Woodland 1
  0x3A522300, // BRDF | Woodland 0
  0x6E7B4C00, // BRDF | Woodland 2
  0x8B7F3D00, // BRDF | Woodland 3
  0x32532208, // Barber bank | Salal
  0x213D1E00, // Barber bank | Shade
  0x5F7A3500, // Barber bank | New buds
  0x3D613100, // Barber bank | Mahonia
  0x566B2A00, // CHAN | Creeper 3
  0x3F552408, // Garden | Leaf0_1
  0x4A632C08, // Garden | Leaf0_2
  0x55713308, // Garden | Leaf0_3
  0x33461D08, // Garden | Leaf0_0
  0x7F754408, // CEC | Weathered grass
  0x4D642E08, // CEC | Sedge
  0x73864900, // CEC | Fresh growth
  0x37542808, // CEME | Salal
  0x647B4308, // CEME | Young leaf
  0x2C4D2808, // CEML | Evergreen
  0x65844000, // CEML | New growth
  0x2D4E2300, // Chan bank | Laurel
  0x647E3900, // Chan bank | Acid
  0x46673200, // Chan bank | Wax
  0x243B1900, // Chan bank | Underside
  0x405E3C02, // Chan bank | Silver green
  0x67814600, // Chan bank | Bud
  0x28482C00, // Chan bank | Rhododendron
  0x31541E00, // Chan bank | Privet
  0x4F712B00, // Chan bank | New growth
  0x60782A08, // Continuing | Leaf 3
  0x44583208, // Continuing | Leaf 0
  0x55702908, // Continuing | Leaf 1
  0x3A632808, // Continuing | Leaf 2
  0x903D2F00, // DMP, PAPC | Dogwood red
  0x5A7F3508, // DPAV | New leaves
  0x6B7A4908, // EOS | Leaf 3
  0x4F5E2F08, // EOS | Leaf 1
  0x536B3908, // EOS | Leaf 2
  0x35491F08, // EOS | Leaf 0
  0x7E6F4408, // EOS | Leaf 4
  0x58773000, // Health | Groundcover 3
  0x6E873A00, // Health | Groundcover 4
  0x8F734400, // Health | Groundcover 6
  0x7F844E00, // Health | Groundcover 5
  0x70875200, // FNH | Laurel 4
  0x57704000, // FNH | Laurel 3
  0x858D5B00, // FNH | Laurel 5
  0x617B3E00, // GMCG | Spring growth
  0x636B3A08, // Hebb | Sedge 3
  0x44613A08, // Hebb | Sedge 1
  0x5D6D3508, // Hebb | Sedge 2
  0x354D1F08, // Hebb | Sedge 0
  0x7F693F08, // Hebb | Sedge 4
  0x4A6D3600, // Keevil | Groundcover 1
  0x3A5E3400, // Keevil | Groundcover 0
  0x65823400, // Keevil | Groundcover 2
  0x31522300, // Keevil | Groundcover 3
  0x73814408, // Ladha approach | Sedge
  0x8A984B00, // Ladha approach | New shoots
  0x763D2808, // Ladha approach | Copper leaf
  0x6F7D3C08, // Math | Hedge 3
  0x5F653A08, // MEDC | Evergreen 3
  0x4B603508, // MEDC | Evergreen 2
  0x7A845800, // MOAS | Reed blade
  0x9EA25300, // MSL | Barberry 4
  0x7E904B00, // MSL | Barberry 3
  0xA9A26900, // MSL | Barberry 5
  0x768B4E00, // MUSC | New growth
  0x4B6C3A08, // MUSC | Fern
  0x56735008, // MacIsaac | Sedge 2
  0x747C4608, // MacIsaac | Sedge 1
  0x837F5708, // MacIsaac | Sedge 3
  0x52643508, // MacIsaac | Sedge 0
  0xB0B0B008, // Marsh | Sedge fans
  0x364C1D08, // Nine court | Vine leaf 3
  0x64783508, // Nine court | Vine leaf 4
  0x5E6E2F08, // Nine court | Vine leaf 1
  0x2E4F1208, // Nine court | Vine leaf 2
  0x3E592208, // Nine court | Vine leaf 0
  0x425D3208, // OAB | Ivy 1
  0x5C6E3508, // OAB | Ivy 3
  0x556A3B08, // OAB | Ivy 2
  0x2D472208, // OAB | Ivy 0
  0x7B714008, // OAB | Ivy 4
  0x293F1B00, // Rose steps | Pruned yew
  0x3A512600, // Rose steps | Glossy laurel
  0x5E773400, // Rose steps | Early shoots
  0x314B2308, // PARH | Ivy
  0x5A6E3008, // PARH | New ivy
  0x4A6C3A00, // PPAV | Young shoots
  0x7F824708, // PPAV | Sedge
  0x58722A08, // Parkade | Hedge 2
  0x5E803808, // Parkade | Hedge 3
  0x586C3A00, // Parterre | Olive
  0x38532308, // Parterre | Hedge on the remaining rose plants
  0x355B3808, // Parterre | Leaf
  0x61752B00, // Rec North | Fescue
  0x4A602A08, // Rec North | Sedge
  0x6D8A4200, // Rose steps | Dogwood tips
  0x3A562600, // Rose steps | Dogwood shade
  0x556F2E00, // Rose steps | Dogwood green
  0x7F844908, // SHED | Sedge
  0x31583108, // SHED | Low hedge
  0x9C916108, // SITK | Grass blades
  0x4C5A2408, // Sedgewick | Leaves2
  0x57693508, // Sedgewick | Leaves3
  0x716D3908, // Sedgewick | Leaves4
  0x6B442D08, // Sedgewick | Leaves5
  0x556B3800, // Field | green
  0x38512908, // Field | leaf
  0x6A793A00, // Field | olive
  0x466B2608, // Swing | Low foliage 1
  0x5D7E3D08, // Swing | Low foliage 3
  0x50733208, // Swing | Low foliage 2
  0x3A5C2F08, // Swing | Low foliage 0
  0x60733700, // Tamarack | olive
  0x2F462A05, // Tamarack | fir
  0x405E2308, // Tamarack | leaf
  0x5D7A3308, // TEF3 | New leaves
  0x71654500, // TRF29 | Groundcover 3
])
