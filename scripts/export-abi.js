import { artifacts } from 'hardhat';
import fs from 'node:fs';
async function main() {
  const artifact = await artifacts.readArtifact('CredentialRegistry');
  fs.writeFileSync('frontend/contract_abi.json', JSON.stringify(artifact.abi, null, 2));
}
main().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
