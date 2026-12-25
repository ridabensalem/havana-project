// Fails if the copied tokens or fonts differ from design/, or if a colour is written by hand.
import { readdirSync, readFileSync } from 'node:fs';
import { dirname, join, relative } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontend = join(dirname(fileURLToPath(import.meta.url)), '..');
const design = join(frontend, '../design');
const styles = join(frontend, 'projects/ui/src/styles');
const problems = [];

const same = (a, b) => readFileSync(a).equals(readFileSync(b));
const copies = ['tokens.css', ...readdirSync(join(design, 'fonts')).map((f) => `fonts/${f}`)];
for (const file of copies) {
  if (!same(join(design, file), join(styles, file))) problems.push(`${file} differs from design/`);
}

const colour = /#[0-9a-f]{3,8}\b|\b(rgb|hsl|oklch)a?\(/i;
for (const entry of readdirSync(join(frontend, 'projects'), { recursive: true })) {
  const file = join(frontend, 'projects', entry);
  if (
    !/\.(css|html|ts)$/.test(file) ||
    /\.spec\.ts$|\/generated\/|\/styles\/(tokens|fonts)/.test(file)
  )
    continue;
  readFileSync(file, 'utf8')
    .split('\n')
    .forEach((line, i) => {
      if (colour.test(line))
        problems.push(`${relative(frontend, file)}:${i + 1} use a token: ${line.trim()}`);
    });
}

if (problems.length) {
  console.error(problems.join('\n'));
  process.exit(1);
}
console.log('Tokens and fonts match the design, and no colour is written by hand.');
