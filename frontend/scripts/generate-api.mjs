// Asks the running API container for its description, then writes the typed client.
import { execFileSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const frontend = join(dirname(fileURLToPath(import.meta.url)), '..');
const schema = execFileSync(
  'docker',
  // prettier-ignore
  ['compose', 'exec', '-T', 'api', 'python', 'manage.py', 'spectacular',
    '--format', 'openapi-json', '--validate', '--fail-on-warn'],
  { cwd: join(frontend, '..'), encoding: 'utf8', stdio: ['ignore', 'pipe', 'inherit'] },
);
writeFileSync(join(frontend, 'projects/api/openapi.json'), schema.trimEnd() + '\n');
execFileSync('npx', ['ng-openapi-gen'], { cwd: frontend, stdio: 'inherit' });
