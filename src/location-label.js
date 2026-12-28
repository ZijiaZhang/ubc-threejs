// Keep this lookup independent of the scene and map data. The launch menu
// needs only the selected landmark, before the walking bundle is loaded.
const codes=new Map([
  ['Irving K. Barber Learning Centre','IBLC'],
  ['Koerner Library','KLIB'],
  ['Chan Centre','CHAN'],
  ['Museum of Anthropology','MOA'],
  ['Nitobe Memorial Garden','NITO'],
  ['AMS Student Nest','NEST'],
  ['UBC Bookstore','BOOK'],
  ['UBC Exchange','TRAN'],
  ['Beaty Biodiversity Museum','BETY'],
  ['Marine Drive Residence','MAR3'],
  ['Orchard Commons','ORCH'],
  ['Acadia Commonsblock','ACOM'],
  ['Thunderbird Stadium','STAD'],
  ['UBC Botanical Garden','BOT1'],
  ['Ladner Clock Tower','CLCK'],
  ['Henry Angus Building','ANGU'],
  ['Earth Sciences Building','ESB'],
  ['Forest Sciences Centre','FSC'],
  ['Robert H. Lee Alumni Centre','ALUM'],
  ['UBC Aquatic Centre','AQUA'],
  ['Allard Hall','ALRD'],
])

const categories=new Map([
  ['Library Garden','Green space'],
  ['Buck Fountain','Landmark'],
  ['Main Mall','Promenade'],
  ['Main Mall South','Promenade'],
  ['Martha Piper Plaza','Landmark'],
  ['Rose Garden','Viewpoint'],
  ['Wesbrook Village','Neighbourhood'],
  ['UBC Farm','Research site'],
  ['Point Grey','Vancouver'],
  ['Engineering Cairn','Landmark'],
  ['Wreck Beach','Beach'],
  ['Tower Beach','Beach'],
  ['Acadia Beach','Beach'],
  ['Spanish Banks','Beach'],
  ['Neville Scarfe Building','SCRF'],
])

export const locationCode=name=>codes.get(name)
export const locationLabel=(name,code)=>code || locationCode(name) || categories.get(name) || 'Campus'
