// For the test tools: the start menu keeps its graphics settings in a sheet
// (#graphics). A test opens it before it sets one. On an upright screen the
// sheet lies over the menu, so close it before place, time or Start walk. In
// a wide window it stands at the right and covers only the arrows of the
// places and the links. On a build from before the sheet both do nothing.
const isOpen=page=>page.evaluate(()=>!!document.querySelector('#graphics')?.open)

export async function openGraphics(page) {
  if (!await page.locator('#open-graphics').count() || await isOpen(page)) return
  await page.locator('#open-graphics').click()
  await page.locator('#graphics .sheet-list').waitFor()
}

export async function closeGraphics(page) {
  if (!await isOpen(page)) return
  await page.locator('#close-graphics').click()
  await page.locator('#graphics').waitFor({state:'hidden'})
}
