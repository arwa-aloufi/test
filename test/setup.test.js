import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Setup', function () {
  it('sets deployer as admin', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    expect(await r.getAdmin()).to.equal(admin.address);
  });
  it('starts with no approved issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    expect(await r.isIssuer(issuer.address)).to.equal(false);
  });
  it('emits initialization event', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.deploymentTransaction()).to.emit(r, 'AdminInitialized').withArgs(admin.address);
  });
});
