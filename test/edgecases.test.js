import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Edge cases', function () {
  it('rejects reissuance of a revoked credential ID', async function () {
    const { registry: r, issuer, id } = await loadFixture(issuedFixture);
    await r.connect(issuer).revokeCredential(id);
    await expect(
      r.connect(issuer).issueCredential(id, ethers.id('replacement'))
    ).to.be.revertedWithCustomError(r, 'CredentialAlreadyExists');
  });
  it('revoked hash stays reserved', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await r.connect(issuer).revokeCredential(id);
    await expect(
      r.connect(secondIssuer).issueCredential(ethers.id('new'), hash)
    ).to.be.revertedWithCustomError(r, 'DocumentHashAlreadyRegistered');
  });
  it('mismatch takes precedence over revoked', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await r.connect(issuer).revokeCredential(id);
    expect(await r.verifyCredential(id, ethers.ZeroHash)).to.equal(1n);
  });
  it('admin is not issuer by default', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.issueCredential(id, hash)).to.be.revertedWithCustomError(
      r,
      'UnauthorizedIssuer'
    );
  });
  it('re-authorized original issuer can revoke', async function () {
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
    await r.addIssuer(issuer.address);
    await r.connect(issuer).revokeCredential(id);
    expect(await r.verifyCredential(id, hash)).to.equal(2n);
  });
});
