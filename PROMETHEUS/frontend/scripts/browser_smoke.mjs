import { browserEngine, launchOptions } from './browser_config.mjs';
let browser;
try {
  browser = await browserEngine().launch(launchOptions());
  const page = await browser.newPage();
  await page.setContent('<button id="change">Change</button><output id="result">before</output><script>document.querySelector("#change").onclick=()=>document.querySelector("#result").textContent="after"</script>');
  if (await page.locator('#result').textContent() !== 'before') throw new Error('Initial DOM assertion failed');
  await page.locator('#change').click();
  if (await page.locator('#result').textContent() !== 'after') throw new Error('Interaction assertion failed');
  console.log('PASS: browser launched, rendered, interacted, and updated the DOM.');
} catch (error) {
  console.error('FAIL: browser smoke test:', error.message);
  process.exitCode = 1;
} finally {
  if (browser) await browser.close();
}
