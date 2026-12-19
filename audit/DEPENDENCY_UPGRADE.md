# Dependency upgrade verification

Checked on 2026-12-19 using Node.js 22.22.1.

The original npm audit reported 17 vulnerable package entries. The project now
uses Hardhat 3.25.0, Ethers 6, Mocha 12 and explicit supported Hardhat plugins.
The lockfile and package overrides select patched glob, minimatch, WebSocket
and Zod releases. No npm advisories are suppressed.

Hardhat's validator still uses Zod 3's diagnostic alias. The automatic
`postinstall` script in [the tracked compatibility patch](../scripts/patch-hardhat-zod.js)
changes that lookup to Zod 4's `issues` property. The utility is pinned to
version 3.0.9. A source-shape guard stops installation if the expected code
changes. Review this patch when upgrading the tooling. Install with npm lifecycle
scripts enabled. [The tooling regression check](../scripts/check-tooling.js)
checks both successful validation and rejection of invalid configuration through
the Hardhat CLI.

| Check | Observed result |
|---|---|
| `npm.cmd ci` | Clean installation succeeds and reapplies the compatibility patch. |
| `npm.cmd audit` | 0 vulnerabilities across all severity levels. |
| `npm.cmd run test:tooling` | Valid configuration accepted; invalid configuration rejected with diagnostics. |
| `npm.cmd run compile` | Successful; compiler remains Solidity 0.8.24. |
| `npm.cmd test` | 35 passing tests. |
| `npm.cmd run coverage` | 35 passing tests; 100% line and statement coverage. |
| `npm.cmd run abi` | Successful; exported frontend ABI matches the original exactly. |
| `npm.cmd run gas` | Successful deployment, authorization, issuance, revocation and removal on the local simulated network. |
| `npm.cmd test -- --gas-stats` | 35 passing tests and a gas statistics report. |
| Slither 0.11.6 | 6 contracts analyzed with 102 detectors; one existing timestamp finding. |

The final Slither run reused the compiled artifacts with
`--hardhat-ignore-compile`. An earlier full Slither compilation and scan also
completed during the migration. The timestamp finding concerns the issuer-address
comparison in `getCredential`; it is separate from the npm dependency findings
and is retained for review.

See [the current npm audit](./npm-dependencies-current.json) and
[the current Slither scan](./slither-hardhat3-current.txt). Historical scans and
gas baselines were preserved. Advisory data can change after this verification.

The original contract test assertions and Solidity sources were preserved.
No Sepolia deployment, wallet signing or live blockchain transaction was performed.
