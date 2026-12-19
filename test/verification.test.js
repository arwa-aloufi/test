import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Verification', function () {
  it('returns Valid publicly', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    expect(await r.connect(publicUser).verifyCredential(id, hash)).to.equal(3n);
  });
  it('returns HashMismatch', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    expect(await r.verifyCredential(id, ethers.id('changed'))).to.equal(1n);
  });
  it('returns NotFound', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    expect(await r.verifyCredential(id, hash)).to.equal(0n);
  });
  it('rejects missing record read', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.getCredential(id)).to.be.revertedWithCustomError(r, 'CredentialNotFound');
  });
  it('returns public record', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(issuedFixture);
    expect((await r.connect(publicUser).getCredential(id)).documentHash).to.equal(hash);
  });
});
