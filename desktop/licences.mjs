// Writes the licences of all the parts inside the program into one file, which goes along with it.
//   node desktop/licences.mjs <file>        build.sh runs this
import { execFileSync } from 'node:child_process';
import { existsSync, readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve as path } from 'node:path';

const out = path(process.argv[2]);
process.chdir(import.meta.dirname);
const run = (command, ...args) => execFileSync(command, args, { encoding: 'utf8', maxBuffer: 2 ** 28 });
const target = run('rustc', '-vV').match(/^host: (.*)$/m)[1];
const { packages, resolve } = JSON.parse(run('cargo', 'metadata', '--locked', '--format-version', '1', '--filter-platform', target));

// From the program down to everything that is not only there to build it. A set also visits what is added on the way.
const inside = new Set([resolve.root]);
for (const id of inside) {
  const { deps } = resolve.nodes.find((node) => node.id === id);
  for (const { pkg, dep_kinds: kinds } of deps) if (kinds.some(({ kind }) => kind === null)) inside.add(pkg);
}
inside.delete(resolve.root);

const texts = new Map(); // text → the parts it came with
const add = (text, part) => {
  const tidy = text.replace(/\r\n?/g, '\n').trim();
  texts.set(tidy, [...(texts.get(tidy) ?? []), part]);
};
const without = [];
const parts = packages.filter(({ id }) => inside.has(id)).sort((a, b) => a.name.localeCompare(b.name) || a.version.localeCompare(b.version));
for (const { name, version, manifest_path: manifest } of parts) {
  const files = readdirSync(dirname(manifest), { withFileTypes: true }).filter((f) => f.isFile() && /^(licen[cs]e|copying|copyright|notice|unlicen[cs]e)/i.test(f.name));
  for (const file of files) add(readFileSync(join(dirname(manifest), file.name), 'utf8'), `${name} ${version}`);
  if (!files.length) without.push(name);
}
if (parts.some(({ name }) => name === 'webview2-com-sys')) add(readFileSync('webview2.txt', 'utf8'), 'Microsoft WebView2 loader');
const rust = join(run('rustc', '--print', 'sysroot').trim(), 'share', 'doc', 'rust', 'COPYRIGHT-library.html');
if (existsSync(rust)) {
  const signs = { lt: '<', gt: '>', quot: '"', amp: '&' };
  add(readFileSync(rust, 'utf8').replace(/<(head|style)[\s\S]*?<\/\1>/g, '').replace(/<[^>]+>/g, '')
    .replace(/&#(\d+);/g, (all, code) => String.fromCodePoint(code)).replace(/&(lt|gt|quot|amp);/g, (all, name) => signs[name])
    .replace(/[ \t]+$/gm, '').replace(/\n{3,}/g, '\n\n'), 'Rust standard library');
}

const list = parts.map(({ name, version, license, authors, repository }) => [`${name} ${version}`, license ?? 'see below', repository,
  without.includes(name) && `by ${authors.join(', ') || 'its contributors'}`].filter(Boolean).join(' | '));
writeFileSync(out, `${[
  'Site Tally is free under the MIT licence. The program for computers contains these parts by others, under their own licences:',
  list.join('\n'),
  ...[...texts].map(([text, names]) => `${'-'.repeat(80)}\n${names.join(', ')}\n\n${text}`),
].join('\n\n')}\n`);
console.log(`${parts.length} parts, ${texts.size} texts, Rust: ${existsSync(rust)}; without a text of their own: ${without.join(', ') || 'none'}`);
