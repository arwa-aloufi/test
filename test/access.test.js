import { expect } from 'chai';
import { ethers, loadFixture, deployRegistryFixture, authorizedFixture, issuedFixture } from './helpers/fixtures.js';

describe('Access', function () {
  it('authorizes issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.addIssuer(issuer.address)).to.emit(r, 'IssuerAdded').withArgs(issuer.address);
    expect(await r.isIssuer(issuer.address)).to.equal(true);
  });
  it('rejects non-admin add', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.connect(publicUser).addIssuer(issuer.address)).to.be.revertedWithCustomError(
      r,
      'UnauthorizedAdmin'
    );
  });
  it('rejects zero address', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.addIssuer(ethers.ZeroAddress)).to.be.revertedWithCustomError(r, 'ZeroAddress');
  });
  it('rejects duplicate issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    await expect(r.addIssuer(issuer.address)).to.be.revertedWithCustomError(
      r,
      'IssuerAlreadyAuthorized'
    );
  });
  it('removes issuer', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(authorizedFixture);
    await expect(r.removeIssuer(issuer.address))
      .to.emit(r, 'IssuerRemoved')
      .withArgs(issuer.address);
    expect(await r.isIssuer(issuer.address)).to.equal(false);
  });
  it('rejects unknown removal', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.removeIssuer(issuer.address)).to.be.revertedWithCustomError(
      r,
      'IssuerNotAuthorized'
    );
  });
  it('rejects non-admin removal', async function () {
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
      r.connect(issuer).removeIssuer(secondIssuer.address)
    ).to.be.revertedWithCustomError(r, 'UnauthorizedAdmin');
  });
  it('rejects zero removal', async function () {
    const {
      registry: r,
      admin,
      issuer,
      secondIssuer,
      publicUser,
      id,
      hash,
    } = await loadFixture(deployRegistryFixture);
    await expect(r.removeIssuer(ethers.ZeroAddress)).to.be.revertedWithCustomError(
      r,
      'ZeroAddress'
    );
  });
});
