// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./CredentialVerification.sol";
abstract contract CredentialRevocation is CredentialVerification {
    function revokeCredential(bytes32 credentialId) external onlyIssuer onlyCredentialIssuer(credentialId) {
        Credential storage c = credentials[credentialId];
        if (c.status == CredentialStatus.Revoked) revert CredentialAlreadyRevoked();
        c.status = CredentialStatus.Revoked;
        c.revokedAt = uint64(block.timestamp);
        emit CredentialRevoked(credentialId, msg.sender, c.revokedAt);
    }
}
