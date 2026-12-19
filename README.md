# Academic Credentials Registry

**CYB4333 | Ethereum Smart Contract Group Project**

A system for issuing, verifying, and revoking academic credentials on Ethereum
Sepolia. Solidity contracts store credential identifiers, SHA-256 document hashes,
issuer information, and status. A Streamlit application provides the user interface,
and MetaMask handles wallet ownership verification and transaction signing.

Certificate PDFs and student identity fields are not stored on-chain. The app
retains issued PDFs in private local storage for recovery and duplicate prevention.

## Contents

- [Project overview](#project-overview)
- [Requirements](#requirements)
- [First-time setup](#first-time-setup)
- [Environment activation and daily use](#environment-activation-and-daily-use)
- [Using the application](#using-the-application)
- [Tests and security analysis](#tests-and-security-analysis)
- [Storage and verification rules](#storage-and-verification-rules)
- [Project structure](#project-structure)
- [Dependency maintenance](#dependency-maintenance)
- [Optional contract deployment](#optional-contract-deployment)
- [Troubleshooting](#troubleshooting)
- [Team and submission](#team-and-submission)

## Project overview

| Service | Purpose | Required access |
|---|---|---|
| Verify Certificate | Verify the final PDF or look up a credential by QR code or ID. | Public; no wallet required. |
| Manage Universities | Check university authorization, or authorize and remove issuers. | Public checks; administrator wallet for changes. |
| Issue Certificate | Prepare and register a certificate, then download the final PDF. | Authorized university wallet. |
| Revoke Certificate | Permanently revoke an issued credential. | Original issuing university, still authorized. |

All four services remain visible without a connected wallet. Wallet ownership
verification unlocks privileged controls; each blockchain change requires a
separate transaction approval.

### Network and registry

| Setting | Value |
|---|---|
| Application network | Ethereum Sepolia |
| Chain ID | `11155111` |
| Registry address | `0xC534623B15e4A9fE6E0690E4D56ea619026cCB88` |
| Local application port | `8501` |

The application is pinned to this registry. Changing only the address in `.env`
cannot switch it to another contract. To inspect the public deployment, search
for the registry address on the Sepolia Etherscan explorer.

## Requirements

The commands in this guide use **Windows PowerShell**, with the terminal opened
in the project root: the folder containing `README.md` and `package.json`.

| Requirement | Purpose |
|---|---|
| Node.js 22.22.0 or later in the Node.js 22 release line, including npm | Hardhat compilation, tests, and scripts. |
| Python 3.10, 64-bit, with the Windows Python launcher | Create the app and audit environments used in the examples. |
| Internet access | Download dependencies and compilers, and connect to Sepolia. |
| Sepolia HTTP RPC endpoint | Read the deployed registry and confirm transactions. |
| MetaMask browser extension | Verify wallet ownership and approve blockchain changes. |
| Sepolia test ETH | Pay transaction fees for administrator and university actions. |
| Git, if cloning the project | Obtain the source instead of extracting a supplied ZIP. |

Public verification does not require MetaMask or test ETH. Use fictional
certificates and dedicated demonstration wallets for this educational project.

Check your installed tools in a new PowerShell terminal:

```powershell
node --version
npm.cmd --version
py -3.10 --version
```

This guide uses `npm.cmd` and `npx.cmd` to avoid PowerShell's script wrappers.

## First-time setup

### 1. Open the project folder

Extract the supplied project package, or clone the repository you were given.
From the folder containing the project, run:

```powershell
Set-Location .\Academic-Credentials-Registry
```

Skip this command if your terminal is already in the project root.

### 2. Create and activate the app environment

Create `.venv` once, then activate it:

```powershell
py -3.10 -m venv .venv
.\.venv\Scripts\Activate.ps1
```

The prompt normally begins with `(.venv)` after activation. Skip environment
creation if you already have a working `.venv`.

### 3. Install the application and Node.js dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd ci
```

Wait for each command to finish successfully. The root Python requirements also
install `./frontend/requirements.txt`. Hardhat is installed into `./node_modules/`
by npm; installing Python requirements alone does not install Hardhat.

Keep npm lifecycle scripts enabled. Installation automatically applies the
tracked compatibility patch described under [Dependency maintenance](#dependency-maintenance).

### 4. Create the local configuration

Create `.env` without overwriting an existing file, then open it:

```powershell
if (-not (Test-Path -LiteralPath .env)) {
    Copy-Item -LiteralPath .env.example -Destination .env
}
notepad .env
```

Set the following values and save the file. Replace the RPC placeholder with
your actual endpoint, without the angle brackets:

```ini
SEPOLIA_RPC_URL=<your Sepolia HTTP RPC endpoint>
CONTRACT_ADDRESS=0xC534623B15e4A9fE6E0690E4D56ea619026cCB88
VERIFICATION_BASE_URL=
```

| Variable | Configuration |
|---|---|
| `SEPOLIA_RPC_URL` | Required Sepolia RPC endpoint. |
| `CONTRACT_ADDRESS` | Required; use the exact registry address above. |
| `VERIFICATION_BASE_URL` | Leave empty for the default local app address. For remote verification, use your deployed application's full HTTPS address. |
| `ACR_DOCUMENT_STORE` | Optional storage setting; omit or leave empty to use `./private-certificates/issuance-store/`. |
| `PRIVATE_KEY` | Leave empty for app use; needed only for explicit deployment through the script. |
| `ETHERSCAN_API_KEY` | Leave empty for app use; needed for explorer verification of a new deployment. |

The RPC endpoint and remote verification base must be valid full URLs when
configured; relative paths are not valid values for those settings. This guide
contains no direct endpoint URLs.

Shell environment variables override `.env`, including explicitly empty values.
`LOCAL_RPC_URL`, `ENABLE_DEMO_WRITES`, and configured private keys do not enable
frontend signing. The Streamlit app uses MetaMask and never asks for a seed phrase
or private key.

### 5. Compile the contracts and export the ABI

```powershell
npm.cmd run compile
npm.cmd run abi
```

The ABI is the contract interface used by the frontend and is saved in
`./frontend/contract_abi.json`. Compilation does not deploy a contract.

**`No contracts to compile` is a successful result:** the compiled contracts are
already up to date. To rebuild them explicitly, run:

```powershell
npm.cmd run compile -- --force
```

### 6. Start the application

```powershell
.\.venv\Scripts\python.exe -m streamlit run ./frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Open the local application address displayed by Streamlit. Keep the terminal open.
For wallet actions, use the browser where MetaMask is installed.

To confirm a live registry read, open **Manage Universities**, select **Check**,
enter a valid Ethereum wallet address, and click **Continue**. An authorization
status confirms a successful read. The sidebar network label alone does not
confirm connectivity.

The existing Sepolia registry is sufficient for normal use. No local blockchain
server or new deployment is required.

## Environment activation and daily use

### Choose the correct environment

| Environment | Purpose | Activation command |
|---|---|---|
| `./.venv/` | Run Streamlit and install app dependencies. | `.\.venv\Scripts\Activate.ps1` |
| `./.venv-audit/` | Run Slither and use the same terminal for Hardhat checks. | `.\.venv-audit\Scripts\Activate.ps1` |

Activation applies only to the current terminal. Create the environment before
activating it, and activate it again in each new terminal. Explicit executable
paths in this guide also work without activation.

Hardhat runs through Node.js and `./node_modules/`; it does not depend on which
Python environment is active.

### Restart and stop the app

For a later session, open PowerShell in the project root and run:

```powershell
.\.venv\Scripts\Activate.ps1
.\.venv\Scripts\python.exe -m streamlit run ./frontend/app.py --server.address 127.0.0.1 --server.port 8501
```

Press **Ctrl+C** to stop Streamlit, then run `deactivate` to leave the active
Python environment. Restart Streamlit after changing `.env`. Routine restarts do
not require dependency installation, recompilation, or deployment.

### Switch environments

Stop any running command first. If the app environment is active, switch to an
existing audit environment with:

```powershell
deactivate
.\.venv-audit\Scripts\Activate.ps1
```

To switch back:

```powershell
deactivate
.\.venv\Scripts\Activate.ps1
```

Run `deactivate` only when an environment is active. Separate terminals are also
suitable for app and audit work.

### If PowerShell blocks activation

Allow local activation scripts for the current terminal session, then retry:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\.venv\Scripts\Activate.ps1
```

Use the audit activation command when activating `.venv-audit`. The policy change
ends when the terminal closes. If your computer's policy prevents this change,
continue with the explicit environment executable paths instead.

## Using the application

### Prepare MetaMask

1. Unlock MetaMask in the browser running the application.
2. Enable test networks if needed and select **Sepolia**.
3. Select the correct administrator or authorized university account.
4. Fund accounts that will send transactions with Sepolia test ETH.

Wallet ownership messages are gas-free. Blockchain transactions require test ETH.
A new wallet does not automatically become an administrator or authorized issuer.
If you do not control the registry administrator account, its holder must authorize
your university wallet before issuance is available.

### Authorize or remove a university

1. Open **Manage Universities** and choose **Authorize** or **Remove**.
2. Use **Connect & verify wallet** with the registry administrator account.
3. Approve the ownership message in MetaMask.
4. Enter the university's public wallet address and click **Continue**.
5. Follow the transaction workspace prompts and approve the transaction.
6. Wait for confirmation; use **Check** to inspect the resulting authorization.

Skip authorization if the university is already authorized. Removing a university
does not revoke certificates it issued previously.

### Issue and download a certificate

1. Open **Issue Certificate** and verify the authorized university wallet.
2. Upload a fictional, searchable, unencrypted PDF. It must be at most 10 MiB
   and 99 pages and contain clearly labeled identity fields, for example:

   ```text
   Student ID: DEMO001
   Reference Number: CERT001
   ```

3. Review the automatically detected Student ID and Reference Number. If a value
   is missing or conflicting, correct the source PDF and upload it again.
4. Click **Issue certificate** once. The app prepares or reuses the final PDF,
   Credential ID, and QR code, then requests transaction approval in MetaMask.
5. Approve the transaction and wait for confirmation. Use
   **Check transaction confirmation** when available if confirmation is pending.
6. Download the final registered PDF and retain its Credential ID.

The download becomes available after the transaction and registered record are
validated. The final PDF must be prepared before transaction signing because its
hash is included in the transaction. There are no separate Prepare/Register steps.

Use the exact downloaded PDF for verification. Editing or re-exporting it changes
its hash. Do not repeat issuance while the original transaction is pending.

### Verify a certificate

For full document verification:

1. Open **Verify Certificate** and select the PDF full-verification option.
2. Upload the exact final registered PDF.
3. Click **Verify certificate** and review the result.

| Result | Meaning |
|---|---|
| Valid Certificate | The PDF matches an active registered credential. |
| Document Hash Mismatch | The PDF hash does not match the registered hash. |
| Certificate Revoked | The matching credential has been revoked. |
| Certificate Not Found | The credential has no matching registry record. |

For record lookup, select the QR / ID option, enter a Credential ID or verification
URL, or upload a QR image, then click **Check record**. Record lookup checks status;
it does not prove the integrity of a PDF. A hash mismatch takes precedence over
revoked status when the uploaded document does not match.

### Revoke a certificate

Use a disposable demonstration credential: revocation is permanent.

1. Open **Revoke Certificate**, enter its Credential ID, and click
   **Load credential record**.
2. Select **I understand revocation is permanent**.
3. Click **Request revocation signature** and follow the wallet prompts.
4. Verify and approve with the original issuing university account, which must
   still be authorized.
5. Wait for confirmation, then verify the exact final PDF again. It should show
   **Certificate Revoked**.

## Tests and security analysis

Run these commands from the project root. Hardhat tests and gas measurements use
an ephemeral simulated blockchain; they do not require MetaMask, Sepolia ETH,
a deployment key, or a running Streamlit server.

### 1. Prepare the audit environment

If another Python environment is active, run `deactivate` first. Create the audit
environment once, activate it, and install the separate audit requirements:

```powershell
py -3.10 -m venv .venv-audit
.\.venv-audit\Scripts\Activate.ps1
.\.venv-audit\Scripts\python.exe -m pip install -r requirements-audit.txt
```

Skip creation if `.venv-audit` already exists and works. The prompt normally
begins with `(.venv-audit)` after activation. In later audit sessions, activate
this environment again without recreating it.

If Node.js dependencies have not been installed, run `npm.cmd ci` before testing.

### 2. Run the Hardhat tests

Compile and run the full suite:

```powershell
npm.cmd run compile
npm.cmd test
```

Read the final `passing` and `failing` summary. Investigate any failed test by its
name and error message. `$LASTEXITCODE` is `0` after a successful command.

To run one test file:

```powershell
npx.cmd hardhat test ./test/issuance.test.js
```

Replace the filename with another test in `./test/`, such as `access.test.js`,
`verification.test.js`, or `revocation.test.js`.

Check the tooling's configuration validation after installation or dependency updates:

```powershell
npm.cmd run test:tooling
```

Expect confirmation that valid configuration is accepted and invalid configuration
is rejected with readable diagnostics.

### 3. Measure contract coverage

```powershell
npm.cmd run coverage
```

Read the terminal coverage table and open the generated
[HTML report](./coverage/html/index.html). The report is created by the command
and is absent from a fresh source package. Hardhat 3 provides coverage directly
through `hardhat test --coverage`.

### 4. Run Slither

Confirm installation, then analyze the project:

```powershell
.\.venv-audit\Scripts\slither.exe --version
.\.venv-audit\Scripts\slither.exe . --disable-color
```

The final `.` means the project root. Slither analyzes Solidity for potential
security issues; it does not send transactions. Read each detector message,
severity, and source location. A nonzero exit code may indicate findings or an
execution failure, so inspect the output before interpreting the result.

To retain a new scan without replacing historical reports:

```powershell
$scanStamp = Get-Date -Format 'yyyyMMdd-HHmmss-fff'
.\.venv-audit\Scripts\slither.exe . --disable-color --json "./audit/slither-$scanStamp.json"
```

To analyze an existing fresh build without recompiling it:

```powershell
npm.cmd run compile
.\.venv-audit\Scripts\slither.exe . --hardhat-ignore-compile --disable-color
```

Use the normal scan if the build is missing or outdated. Run Slither and other
build commands sequentially because Slither's normal workflow can clean artifacts.

### 5. Check npm dependencies and gas usage

```powershell
npm.cmd audit
npm.cmd test -- --gas-stats
npm.cmd run gas
```

The gas script performs a local deployment and measures authorization, issuance,
revocation, and removal. Preserve the historical measurements in `./gas/`.
`REPORT_GAS` and the old `hardhat coverage` command are no longer used.

When finished, run `deactivate` to leave the active audit environment.

### Saved verification evidence

The [dependency upgrade record](./audit/DEPENDENCY_UPGRADE.md) documents the checks
performed on **2026-12-19**: 35 passing contract tests, 100% line and statement
coverage, and zero npm vulnerabilities at scan time. It also records successful
ABI export, gas measurements, and configuration validation.

The [saved Slither scan](./audit/slither-hardhat3-current.txt) reports one existing
timestamp finding in `getCredential`, concerning an issuer-address comparison.
Review this finding separately from the
[npm dependency audit](./audit/npm-dependencies-current.json). These are saved
results; rerun the commands above for the current installation and advisory data.
Automated tests do not establish live MetaMask signing coverage.

## Storage and verification rules

### Document identity and recovery

The issuing university, extracted Student ID, and extracted Reference Number
define one permanent certificate identity. New IDs are deterministic. Repeated
preparation reuses the existing identity and exact prepared bytes; editing a PDF
does not create another credential for that same identity. Content fingerprints
also prevent assigning the same document to another identity.

Missing or conflicting identity fields block issuance. Text PDFs and PDF form
fields are supported; image-only scans need a searchable text layer. OCR is not
used. Both source and final PDFs are limited to 10 MiB. Preparation adds a
verification appendix and may invalidate existing PDF digital signatures.

### Private local storage

Canonical PDFs and the private JSON index are retained in
`./private-certificates/issuance-store/`, which is ignored by Git. Student IDs
and references are hashed in the index; retained PDFs contain their original
content. Public PDF verification processes uploaded files in memory.

Back up the **entire storage folder** and preserve it, along with `.env`, during
updates or moves. If `ACR_DOCUMENT_STORE` is configured, preserve that complete
folder instead. Missing or damaged index/PDF data blocks recreation rather than
assigning a replacement. There is no external database or second app server.

For older certificates, upload the original prepared or registered PDF to adopt
its existing ID. Existing manual-reference mappings for the same issuer and exact
content can be retained. The contract has no student/reference fields, so unknown
historical originals cannot automatically be linked to old random IDs.

### Wallet and transaction checks

Wallet ownership verification is scoped to the session, registry, and role and
expires after 15 minutes. Account or network changes lock privileged workflows
again, and permissions are rechecked on server reruns. Ownership verification
does not approve a transaction.

Confirmation checks the verified sender, Sepolia chain, successful receipt,
expected call data, registry events, and resulting state. Supported MetaMask
Delegation Manager transactions are validated as strict single zero-value inner
calls to the configured registry. Unknown wrappers and batches are rejected.
If a transaction appears pending, inspect its confirmation before retrying.

### QR links and remote access

QR lookup verifies the record, not PDF integrity. Verification URLs must match
the configured application, registry, and network. Local loopback links open the
scanning device itself, so remote verification requires a reachable HTTPS app
address configured before certificate preparation. QR image uploads also work
locally without a second server.

## Project structure

| Relative path | Purpose |
|---|---|
| `./contracts/` | Solidity contracts for access, data, issuance, verification, and revocation. |
| `./frontend/app.py` | Streamlit entry point and service workflows. |
| `./frontend/blockchain.py` | Registry reads, transaction encoding, and confirmation validation. |
| `./frontend/wallet_auth.py` | Wallet ownership challenges and session validation. |
| `./frontend/wallet_component.py` and `./frontend/wallet.js` | Browser wallet integration. |
| `./frontend/certificate_fields.py` | Extract Student ID and Reference Number from PDFs. |
| `./frontend/pdf_tools.py` and `./frontend/utils.py` | PDF preparation, QR handling, hashing, and validation. |
| `./frontend/credential_store.py` | Persistent document identity and recovery storage. |
| `./frontend/ui.py`, `./frontend/styles.css`, and `./.streamlit/config.toml` | Shared interface, styling, and theme. |
| `./test/` | Contract tests and deployment fixtures. |
| `./scripts/` | Deployment, ABI export, gas benchmarking, and tooling maintenance. |
| `./audit/` | Saved security scans and dependency verification evidence. |
| `./gas/` | Historical gas measurements. |
| `./requirements.txt` | App dependencies, including frontend requirements. |
| `./requirements-audit.txt` | Separate Slither dependency pin. |
| `./package.json` and `./package-lock.json` | Node.js commands, dependencies, and reproducible dependency versions. |
| `./hardhat.config.js` | Compiler, plugins, network, and explorer-verification settings. |

For more detail, see the [system design](./docs/DESIGN.md) and
[Arabic project guide](./docs/PROJECT_EXPLANATION_AR.md).

## Dependency maintenance

The project uses ES modules and explicit Hardhat 3 plugins for Ethers, Mocha,
Chai matchers, network helpers, and explorer verification. Solidity remains at
version `0.8.24`.

Overrides in `./package.json` select patched versions of `glob`, `minimatch`,
`ws`, and Zod. The Hardhat validator utility is pinned to the reviewed version.
During `npm.cmd ci` or `npm.cmd install`,
[the compatibility script](./scripts/patch-hardhat-zod.js) changes the validator's
Zod 3 diagnostic lookup from `errors` to Zod 4's `issues`. It preserves validation
and stops installation if the expected implementation changes unexpectedly.

Keep npm lifecycle scripts enabled and review this patch when upgrading Hardhat
or Zod. After a dependency update, repeat the Hardhat tests, tooling validation,
coverage, ABI export, gas checks, npm audit, and Slither analysis described above.
Audit results depend on both installed versions and advisory data at scan time.

## Optional contract deployment

Normal app use does not require this section. To deploy a separate contract,
configure a dedicated Sepolia test deployment key in `.env` and run:

```powershell
npx.cmd hardhat run ./scripts/deploy.js --network sepolia
npx.cmd hardhat verify --network sepolia YOUR_NEW_CONTRACT_ADDRESS
```

Explorer verification also requires `ETHERSCAN_API_KEY`. Deployment sends a live
Sepolia transaction and requires test ETH. The new contract has its own
administrator and initially no authorized issuers.

The Streamlit app remains pinned to the original registry. Supporting another
deployment requires coordinated application changes; changing `.env` alone is
insufficient. Never commit deployment keys or use them for frontend signing.

## Troubleshooting

| Symptom | Resolution |
|---|---|
| `node`, `npm.cmd`, or `py` is not recognized | Install the required software and reopen the terminal. Check the Python launcher is installed. |
| `hardhat` is not recognized | Run `npm.cmd ci` from the project root, then retry compilation. Python dependency installation does not install Hardhat. |
| `No contracts to compile` | This is normal: compiled files are current. Use `npm.cmd run compile -- --force` only when an explicit rebuild is needed. |
| `No module named streamlit` | Install `./requirements.txt` using `.\.venv\Scripts\python.exe`. |
| Activation scripts are blocked | Follow the process-scoped activation instructions above, or use explicit environment executable paths. |
| Missing or invalid ABI | Run `npm.cmd run compile`, then `npm.cmd run abi`. |
| Blockchain connection fails or the chain is incorrect | Check the Sepolia RPC endpoint, provider access, and exact registry address. Restart Streamlit after configuration changes. |
| `.env` changes appear ignored | Remove or correct conflicting shell environment variables, then restart Streamlit. |
| MetaMask is unavailable or access is rejected | Use the extension's browser, unlock MetaMask, select Sepolia, and choose the required role's account. |
| A transaction remains pending | Wait and check that transaction's confirmation before submitting another operation. |
| Student ID or Reference Number cannot be detected | Use clearly labeled text or supported PDF form fields. Correct missing/conflicting fields; image-only scans are unsupported. |
| A modified PDF reports a mismatch | Verify the exact final registered PDF downloaded after issuance. |
| Slither executable is missing | Install `./requirements-audit.txt` using `.\.venv-audit\Scripts\python.exe`. |
| Slither cannot find Hardhat or compilation fails | Confirm Node.js is available, run `npm.cmd ci`, and resolve compilation errors before scanning again. |
| Port 8501 is occupied | Stop the other instance or choose another port and set `VERIFICATION_BASE_URL` to match before preparing certificates. |
| QR links fail on another device | Configure a reachable HTTPS app address; a loopback address refers to the scanning device itself. |

## Team and submission

| Member | Student ID | Responsibility |
|---|---|---|
| Arwa Atallah Aloufi | 4455501 | Setup and Data Architecture |
| Shouq Essa Alsayfi | 4455603 | Access Control |
| Jana | TBD | Issuance and PDF Hashing |
| Mona Alharbi | 4455413 | Verification and Revocation |
| Yara | TBD | Testing and Coverage |
| Jana | TBD | Security and Gas Optimization |
| Raghad | TBD | Deployment and Web3 Integration |
| Shaden | TBD | Streamlit User Interface |

Replace placeholders with the actual team details. For a clean source package,
exclude installed libraries, virtual environments, generated build/coverage
outputs, `.env`, private PDFs, and issuance storage. Keep `./package-lock.json`
and the frontend ABI. Install dependencies after extraction.

The source package alone is not the complete Blackboard submission. Include the
separate report PDF and the required repository/explorer-link text file.
Preserve local configuration and issuance storage when updating an existing
installation; an empty source package does not migrate historical identity data.
