import fs from 'node:fs';
import { createRequire } from 'node:module';

// Hardhat's validator still reads Zod 3's `errors` alias. Patched Zod 4
// exposes the same diagnostics through `issues`. Keep invalid configs readable.
const require = createRequire(import.meta.url);
const target = require.resolve('@nomicfoundation/hardhat-zod-utils');
const source = fs.readFileSync(target, 'utf8');
const before = 'result.error.errors.map((issue) => ({';
const after = 'result.error.issues.map((issue) => ({';

if (source.includes(before)) {
  if (source.split(before).length !== 2) {
    throw new Error('Unexpected Hardhat validator structure; review the Zod compatibility patch.');
  }
  fs.writeFileSync(target, source.replace(before, after));
  console.log('Applied Hardhat diagnostic compatibility patch for Zod 4.');
} else if (!source.includes(after)) {
  throw new Error('Hardhat validator changed; review the Zod compatibility patch before continuing.');
}
