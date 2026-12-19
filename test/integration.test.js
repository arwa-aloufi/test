import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Lifecycle', function () {
  it('complete lifecycle', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await r.addIssuer(issuer.address);
    await r.connect(issuer).issueCredential(id, hash);
    expect(await r.verifyCredential(id, hash)).to.equal(3n);
    await r.connect(issuer).revokeCredential(id);
    expect(await r.verifyCredential(id, hash)).to.equal(2n);
  });
  it('removal preserves existing validity', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await r.removeIssuer(issuer.address);
    expect(await r.verifyCredential(id, hash)).to.equal(3n);
    await expect(
      r.connect(issuer).issueCredential(ethers.id('new'), ethers.id('hash'))
    ).to.be.revertedWithCustomError(r, 'UnauthorizedIssuer');
    await expect(r.connect(issuer).revokeCredential(id)).to.be.revertedWithCustomError(
      r,
      'UnauthorizedIssuer'
    );
  });
});
