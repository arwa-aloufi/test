import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Issuance', function () {
  it('stores correct record and event', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    const tx = await r.connect(issuer).issueCredential(id, hash);
    const receipt = await tx.wait();
    const block = await ethers.provider.getBlock(receipt.blockNumber);
    await expect(tx)
      .to.emit(r, 'CredentialIssued')
      .withArgs(id, issuer.address, hash, BigInt(block.timestamp));
    const c = await r.getCredential(id);
    expect(c.documentHash).to.equal(hash);
    expect(c.issuer).to.equal(issuer.address);
    expect(c.issuedAt).to.equal(BigInt(block.timestamp));
    expect(c.revokedAt).to.equal(0n);
    expect(c.status).to.equal(1n);
  });
  it('rejects public issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.connect(publicUser).issueCredential(id, hash)).to.be.revertedWithCustomError(
      r,
      'UnauthorizedIssuer'
    );
  });
  it('rejects zero ID', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    await expect(
      r.connect(issuer).issueCredential(ethers.ZeroHash, hash)
    ).to.be.revertedWithCustomError(r, 'InvalidCredentialId');
  });
  it('rejects zero hash', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    await expect(
      r.connect(issuer).issueCredential(id, ethers.ZeroHash)
    ).to.be.revertedWithCustomError(r, 'InvalidDocumentHash');
  });
  it('rejects duplicate ID', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await expect(
      r.connect(issuer).issueCredential(id, ethers.id('other'))
    ).to.be.revertedWithCustomError(r, 'CredentialAlreadyExists');
  });
  it('rejects duplicate hash across issuers', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    await expect(
      r.connect(secondIssuer).issueCredential(ethers.id('other'), hash)
    ).to.be.revertedWithCustomError(r, 'DocumentHashAlreadyRegistered');
  });
});
