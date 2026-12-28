// Preserve the original numeric IDs for saved links, map searches and bakes.
// The menu, the map's list and the keys 1 to 9 offer these places only, in
// this order, a walk round the middle of the campus. The search of the map
// finds all others too.
const offered = [
  'Main Mall', 'Ladner Clock Tower', 'Irving K. Barber Learning Centre', 'Koerner Library',
  'Martha Piper Plaza', 'Henry Angus Building', 'Earth Sciences Building', 'Beaty Biodiversity Museum',
  'Orchard Commons', 'Forest Sciences Centre', 'UBC Bookstore', 'Robert H. Lee Alumni Centre',
  'AMS Student Nest', 'UBC Aquatic Centre', 'Allard Hall', 'Chan Centre', 'Rose Garden',
  'Museum of Anthropology', 'Nitobe Memorial Garden', 'Wreck Beach',
]

export const suggested=name=>offered.includes(name)
// Numbers of the offered places in a list of all names.
export const offers=names=>offered.map(name=>names.indexOf(name)).filter(i=>i>=0)
