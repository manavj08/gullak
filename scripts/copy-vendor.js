/**
 * Copies Chart.js out of node_modules into static/vendor so the app serves it
 * itself. Keeping it local means no CDN call on page load and no third-party
 * script sitting in front of anyone's money.
 */
const fs = require('fs');
const path = require('path');

const source = path.join(__dirname, '..', 'node_modules', 'chart.js', 'dist', 'chart.umd.js');
const targetDir = path.join(__dirname, '..', 'static', 'vendor');
const target = path.join(targetDir, 'chart.umd.js');

if (!fs.existsSync(source)) {
  console.warn('chart.js not found in node_modules — run npm install first.');
  process.exit(0);
}
fs.mkdirSync(targetDir, { recursive: true });
fs.copyFileSync(source, target);
console.log('Copied chart.js -> static/vendor/chart.umd.js');
