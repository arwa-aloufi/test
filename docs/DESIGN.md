# Design reference
Admin authorizes/removes issuers. Authorized original issuer issues and revokes. Public reads/verifies without wallet. All writes emit events. Zero IDs/hashes and duplicate IDs/hashes are rejected. Revoked records are retained and cannot be reissued using identical ID or hash. Removing issuer does not invalidate existing credentials. PDF and personal data off-chain; only SHA-256, random ID, issuer, timestamps, status on-chain. Verification order: missing (0), mismatch (1), revoked (2), valid (3).

Inheritance: Data -> Access -> Issuance -> Verification -> Revocation -> Registry (only Registry deployed).

| Operation | Admin | Issuer | Public |
|---|---|---|---|
| add/remove issuer | yes | no | no |
| issue | only if also issuer | yes | no |
| revoke | only if original authorized issuer | own only | no |
| verify/get/isIssuer/getAdmin | yes | yes | yes |

State: NotIssued -> Active -> Revoked. No reverse transitions. Mappings provide direct lookup; enum constrains state; struct groups fields; bytes32 holds SHA-256 and a credential identifier. One Streamlit server at port 8501 exposes all four services. Python/Web3.py performs reads and independent receipt/state checks; a Streamlit Components V2 component requests on-demand MetaMask signing in the same browser application. No private-key signing or separate wallet server is used by the frontend.

Issuance is one explicit component-button action after wallet ownership/role verification. The selected university wallet, Student ID and certificate reference number automatically extracted from PDF text/form fields define a permanent identity. No manual identity inputs are displayed. Missing or conflicting values stop issuance. New IDs derive deterministically from that identity. A locked local JSON index binds it to the first accepted document fingerprint and exact canonical PDF; prepared legacy IDs are adopted unchanged. The index stores hashes rather than raw student/qualification fields; canonical PDFs live in the ignored private-certificates folder. This persistent folder must be backed up and preserved. Duplicate documents under different identities, changed content under the same identity and modified prepared PDFs are rejected. Metadata-only source reexports reuse the stored exact PDF. Record/file corruption fails closed.

An Issue certificate click produces a one-time preparation trigger. Python validates the verified wallet and request token, reuses/reserves the permanent identity, performs chain preflight and returns the exact encoded intent. The same browser component continues into MetaMask only when it remembers that explicit click. A fresh page cannot auto-sign a server-provided intent. Confirmation polling performs reads only; successful receipt and matching state unlock the final download. Signing rejection, transaction failure and restart preserve the ID and canonical PDF. The private index serializes concurrent requests and stores submitted hashes for recovery. No separate database server is needed.

QR / ID lookup checks recorded status only; full PDF verification hashes the exact uploaded bytes. Privileged intents bind operation, arguments, calldata, registry, originating section, verified wallet and request token. Contract permissions remain authoritative. The application uniqueness rule assumes official student and certificate references are embedded consistently in the PDF. Image-only scans require searchable text. Existing exact-content manual mappings are aliased to the extracted identity without changing their ID. An unrelated altered copy with falsified references cannot be recognized universally without an authoritative student/award registry; legacy random-ID certificates require importing their original prepared PDF and correct references. Direct transactions through other clients remain subject to the unchanged contract, not the local index.

Wallet verification precedes privileged form entry and certificate preparation.
The administrator first connects and signs a session-specific ownership message;
Python recovers the signer and compares it with getAdmin before exposing add/remove
controls. Issuance similarly requires a recovered authorized issuer before upload,
Credential ID generation, QR creation or PDF preparation. The gas-free personal_sign
challenge binds role, registry, Sepolia, random session nonce and a 15-minute expiry.
Browser role claims are not trusted. Account/network changes invalidate the proof;
Python checks contract permission on every rerun. Transactions still require an
independent approval and must use the verified account. Public reads stay open.
