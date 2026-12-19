import { network } from 'hardhat';
async function main() {
  const { ethers, networkName } = await network.create();
  const registry = await ethers.deployContract('CredentialRegistry');
  const receipt = await registry.deploymentTransaction().wait();
  console.log('Network:', networkName);
  console.log('Contract address:', await registry.getAddress());
  console.log('Deployment transaction:', receipt.hash);
  console.log('Gas used:', receipt.gasUsed.toString());
}
main().catch((e) => {
  console.error(e.message);
  process.exitCode = 1;
});
