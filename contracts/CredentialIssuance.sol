// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./CredentialAccess.sol";
abstract contract CredentialIssuance is CredentialAccess {
    function issueCredential(bytes32 credentialId, bytes32 documentHash) external onlyIssuer {
        if (credentialId == bytes32(0)) revert InvalidCredentialId();
        if (documentHash == bytes32(0)) revert InvalidDocumentHash();
        if (credentials[credentialId].status != CredentialStatus.NotIssued) revert CredentialAlreadyExists();
        if (registeredHashes[documentHash]) revert DocumentHashAlreadyRegistered();
        uint64 issuedAt = uint64(block.timestamp);
        credentials[credentialId] = Credential(documentHash, msg.sender, issuedAt, 0, CredentialStatus.Active);
        registeredHashes[documentHash] = true;
        emit CredentialIssued(credentialId, msg.sender, documentHash, issuedAt);
    }
}
