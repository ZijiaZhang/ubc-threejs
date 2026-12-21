// Preserve the original numeric IDs for saved links, map searches and bakes.
// Only the two lists of suggested starting points omit the outer sites.
const outer = new Set([
  'Acadia Commonsblock', 'Thunderbird Stadium', 'UBC Botanical Garden',
  'Wesbrook Village', 'UBC Farm',
])

export function suggested(name) {
  return !outer.has(name)
}
