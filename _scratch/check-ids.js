const fs = require('fs');
const path = require('path');
const base = path.join(__dirname, '..', 'agent');
const html = fs.readFileSync(path.join(base, 'index.html'), 'utf8');
const js = fs.readFileSync(path.join(base, 'static', 'olivia-ui.js'), 'utf8');

const htmlIds = new Set();
for (const m of html.matchAll(/\bid="([^"]+)"/g)) htmlIds.add(m[1]);

const jsIds = new Set();
for (const m of js.matchAll(/\$\('([^']+)'\)/g)) jsIds.add(m[1]);
// also querySelector style '#id' used with $
for (const m of js.matchAll(/\$\('#([A-Za-z][\w-]*)'\)/g)) jsIds.add(m[1]);

const missing = [...jsIds].filter(id => !htmlIds.has(id)).sort();
const unused = [...htmlIds].filter(id => !jsIds.has(id)).sort();
console.log('HTML ids:', htmlIds.size, ' JS $() ids:', jsIds.size);
console.log('\n=== JS 引用但 HTML 不存在（会报错）===');
console.log(missing.length ? missing.join('\n') : '(none)');
console.log('\n=== HTML 有但 JS 未直接 $() 引用（可能通过 querySelector/委托）===');
console.log(unused.length ? unused.join('\n') : '(none)');
