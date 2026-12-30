const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');

function screenshotPath(requested) {
  const filename = path.basename(requested);
  const root = process.env.CHATIFY_TEST_OUTPUT || process.env.CHATIFY_DOWNLOADS_DIR || '/tmp';
  fs.mkdirSync(root, { recursive: true });
  return path.join(root, filename);
}

async function applyNativeBrowserZoomIn(page, steps) {
  if (process.platform === 'darwin') {
    // A regular Playwright browser context does not guarantee that Chrome has
    // raised the page's native window yet. Raise this exact page before asking
    // AppleScript to resolve Chrome's accessibility window title.
    await page.bringToFront();
    const title = (await page.title()).replaceAll('\\', '\\\\').replaceAll('"', '\\"');
    const script = [
      'tell application "Google Chrome"',
      `set targetTitle to "${title}"`,
      'set targetWindow to missing value',
      'repeat with candidateWindow in windows',
      'if name of candidateWindow contains targetTitle then',
      'set targetWindow to candidateWindow',
      'exit repeat',
      'end if',
      'end repeat',
      'if targetWindow is missing value then set targetWindow to front window',
      'set index of targetWindow to 1',
      'set active tab index of targetWindow to 1',
      'activate',
      'end tell',
      'delay 0.2',
      'tell application "System Events"',
      `repeat ${steps} times`,
      'key code 24 using {command down, shift down}',
      'delay 0.08',
      'end repeat',
      'end tell',
    ].join('\n');
    execFileSync('osascript', ['-e', script], { stdio: 'inherit' });
    return;
  }
  if (process.platform === 'linux') {
    execFileSync('xdotool', [
      'search', '--onlyvisible', '--class', 'google-chrome', 'windowfocus', 'key',
      '--clearmodifiers', ...Array(steps).fill('ctrl+plus'),
    ], { stdio: 'inherit' });
    return;
  }
  throw new Error(`Native browser zoom driver is unavailable on ${process.platform}`);
}

async function captureBrowserScreenshot(page, requested) {
  await page.screenshot({ path: screenshotPath(requested), fullPage: false });
}

module.exports = { applyNativeBrowserZoomIn, captureBrowserScreenshot };
