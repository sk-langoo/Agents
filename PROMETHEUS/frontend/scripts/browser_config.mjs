import {chromium, firefox, webkit} from 'playwright-core';
import {existsSync} from 'node:fs';

// Each launch gets a temporary profile. Keep Chromium's own sandbox enabled.
export function browserEngine() {
  const name = process.env.PROMETHEUS_BROWSER_ENGINE || 'chromium';
  const engine = {chromium, firefox, webkit}[name];
  if (!engine) throw new Error('PROMETHEUS_BROWSER_ENGINE must be chromium, firefox, or webkit');
  return engine;
}
export function launchOptions() {
  const name = process.env.PROMETHEUS_BROWSER_ENGINE || 'chromium';
  const engine = browserEngine();
  const channel = process.env.PROMETHEUS_BROWSER_CHANNEL;
  const configured = process.env.PROMETHEUS_BROWSER_EXECUTABLE || process.env.PROMETHEUS_CHROME;
  const systemChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const executable = configured || (existsSync(engine.executablePath()) ? engine.executablePath() :
    name === 'chromium' && existsSync(systemChrome) ? systemChrome : undefined);
  if (channel && name !== 'chromium') throw new Error('Browser channel selection requires chromium');
  return {...(channel ? {channel} : executable ? {executablePath: executable} : {}),
    headless: process.env.PROMETHEUS_BROWSER_HEADLESS !== 'false', ...(name === 'chromium' ? {chromiumSandbox: true} : {})};
}
