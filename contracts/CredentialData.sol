// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

abstract contract CredentialData {
    enum CredentialStatus { NotIssued, Active, Revoked }
    enum VerificationResult { NotFound, HashMismatch, Revoked, Valid }
    struct Credential {
        bytes32 documentHash;
        address issuer;
        uint64 issuedAt;
        uint64 revokedAt;
        CredentialStatus status;
    }
    address internal immutable admin;
    mapping(address => bool) internal authorizedIssuers;
    mapping(bytes32 => Credential) internal credentials;
    mapping(bytes32 => bool) internal registeredHashes;
    event AdminInitialized(address indexed admin);
    event IssuerAdded(address indexed issuer);
    event IssuerRemoved(address indexed issuer);
    event CredentialIssued(bytes32 indexed credentialId, address indexed issuer, bytes32 documentHash, uint64 issuedAt);
    event CredentialRevoked(bytes32 indexed credentialId, address indexed issuer, uint64 revokedAt);
    error UnauthorizedAdmin();
    error UnauthorizedIssuer();
    error ZeroAddress();
    error IssuerAlreadyAuthorized();
    error IssuerNotAuthorized();
    error InvalidCredentialId();
    error InvalidDocumentHash();
    error CredentialAlreadyExists();
    error DocumentHashAlreadyRegistered();
    error CredentialNotFound();
    error CredentialAlreadyRevoked();
    error NotOriginalIssuer();
}
