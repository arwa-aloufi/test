import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Revocation', function () {
  it('revokes with event and timestamp', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    const tx = await r.connect(issuer).revokeCredential(id);
    const receipt = await tx.wait();
    const b = await ethers.provider.getBlock(receipt.blockNumber);
    await expect(tx)
      .to.emit(r, 'CredentialRevoked')
      .withArgs(id, issuer.address, BigInt(b.timestamp));
    const c = await r.getCredential(id);
    expect(c.revokedAt).to.equal(BigInt(b.timestamp));
    expect(c.status).to.equal(2n);
    expect(c.documentHash).to.equal(hash);
  });
  it('rejects other issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await expect(r.connect(secondIssuer).revokeCredential(id)).to.be.revertedWithCustomError(
      r,
      'NotOriginalIssuer'
    );
  });
  it('rejects public revoker', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await expect(r.connect(publicUser).revokeCredential(id)).to.be.revertedWithCustomError(
      r,
      'UnauthorizedIssuer'
    );
  });
  it('rejects unknown credential', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    await expect(r.connect(issuer).revokeCredential(id)).to.be.revertedWithCustomError(
      r,
      'CredentialNotFound'
    );
  });
  it('rejects repeated revocation', async function () {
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
    await expect(r.connect(issuer).revokeCredential(id)).to.be.revertedWithCustomError(
      r,
      'CredentialAlreadyRevoked'
    );
  });
  it('returns Revoked', async function () {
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
    expect(await r.verifyCredential(id, hash)).to.equal(2n);
  });
});
