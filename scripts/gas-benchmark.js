import { network } from 'hardhat';
async function main() {
  const { ethers, networkName } = await network.create('hardhat');
  if (networkName !== 'hardhat') throw Error('Run on ephemeral Hardhat only');
  const [admin, issuer] = await ethers.getSigners();
  const r = await ethers.deployContract('CredentialRegistry');
  const gas = async (label, tx) => console.log(label, (await (await tx).wait()).gasUsed.toString());
  await gas('Deployment', r.deploymentTransaction());
  await gas('addIssuer', r.addIssuer(issuer.address));
  const id = ethers.id('benchmark'),
    hash = ethers.sha256(ethers.toUtf8Bytes('benchmark'));
  await gas('issueCredential', r.connect(issuer).issueCredential(id, hash));
  await gas('revokeCredential', r.connect(issuer).revokeCredential(id));
  await gas('removeIssuer', r.removeIssuer(issuer.address));
}
main().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
