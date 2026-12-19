import { network } from 'hardhat';
const { ethers, networkHelpers } = await network.create();
const loadFixture = (fixture) => networkHelpers.loadFixture(fixture);
async function deployRegistryFixture() {
  const [admin, issuer, secondIssuer, publicUser] = await ethers.getSigners();
  const registry = await ethers.deployContract('CredentialRegistry');
  await registry.waitForDeployment();
  const id = ethers.id('demo-id'),
    hash = ethers.sha256(ethers.toUtf8Bytes('demo PDF bytes'));
  return { registry, admin, issuer, secondIssuer, publicUser, id, hash };
}
async function authorizedFixture() {
  const f = await deployRegistryFixture();
  await f.registry.addIssuer(f.issuer.address);
  await f.registry.addIssuer(f.secondIssuer.address);
  return f;
}
async function issuedFixture() {
  const f = await authorizedFixture();
  await f.registry.connect(f.issuer).issueCredential(f.id, f.hash);
  return f;
}
export { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture };
