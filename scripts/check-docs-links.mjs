import fs from 'node:fs';
import path from 'node:path';

const roots = [
  'README.md',
  'docs/README.md',
  'docs/current/README.md',
  'docs/interview/README.md',
];

function collect(dir) {
  const entries = fs.readdirSync(dir, { withFileTypes: true });
  for (const entry of entries) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) collect(full);
    else if (entry.name.endsWith('.md')) roots.push(full);
  }
}

collect('docs/current');

const failures = [];
for (const file of roots) {
  if (!fs.existsSync(file)) continue;
  const text = fs.readFileSync(file, 'utf8');
  const linkPattern = /\[[^\]]+\]\(([^)]+)\)/g;
  for (const match of text.matchAll(linkPattern)) {
    let target = match[1].trim();
    if (target.startsWith('<') && target.endsWith('>')) target = target.slice(1, -1);
    target = target.split(/\s+/)[0].split('#')[0];
    if (!target || /^(https?:|mailto:|#)/.test(target)) continue;
    const resolved = path.resolve(path.dirname(file), decodeURI(target));
    if (!fs.existsSync(resolved)) failures.push(`${file}: ${match[1]}`);
  }
}

if (failures.length) {
  console.error(`Broken Markdown links: ${failures.length}`);
  for (const failure of failures) console.error(`- ${failure}`);
  process.exit(1);
}
console.log(`Markdown links OK: ${roots.length} files`);
