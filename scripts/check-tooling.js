import assert from 'node:assert/strict';
import fs from 'node:fs';
import { spawnSync } from 'node:child_process';
import { z } from 'zod';
import { validateUserConfigZodType } from '@nomicfoundation/hardhat-zod-utils';

const schema = z.object({ port: z.number() });
assert.deepEqual(validateUserConfigZodType({ port: 8501 }, schema), []);
const issues = validateUserConfigZodType({ port: 'invalid' }, schema);
assert.equal(issues.length, 1);
assert.deepEqual(issues[0].path, ['port']);
assert.equal(typeof issues[0].message, 'string');

const folder = fs.mkdtempSync('./.cache-tooling-');
const configPath = `${folder}/invalid.config.js`;
try {
  fs.writeFileSync(configPath, `
import config from '../hardhat.config.js';
export default { ...config, networks: { invalid: { type: 'invalid' } } };
`);
  const result = spawnSync(process.execPath, [
    './node_modules/hardhat/dist/src/cli.js', 'compile', '--config', configPath,
  ], { encoding: 'utf8' });
  if (result.error) throw result.error;
  const output = result.stdout + result.stderr;
  assert.notEqual(result.status, 0, 'Invalid network configuration must be rejected');
  assert.match(output, /HHE15|Invalid config/i);
  assert.doesNotMatch(output, /TypeError|Cannot read properties/);
} finally {
  fs.unlinkSync(configPath);
  fs.rmdirSync(folder);
}
console.log('Tooling checks passed: valid configuration accepted; invalid configuration reports diagnostics.');
