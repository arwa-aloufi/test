
// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./CredentialIssuance.sol";

abstract contract CredentialVerification
    is CredentialIssuance
{
    function verifyCredential(
        bytes32 credentialId,
        bytes32 documentHash
    )
        external
        view
        returns (VerificationResult)
    {
        Credential storage c =
            credentials[credentialId];

        if (c.issuer == address(0)) {
            return VerificationResult.NotFound;
        }

        if (c.documentHash != documentHash) {
            return VerificationResult.HashMismatch;
        }

        if (c.status != CredentialStatus.Active) {
            return VerificationResult.Revoked;
        }

        return VerificationResult.Valid;
    }

    function getCredential(
        bytes32 credentialId
    )
        external
        view
        returns (Credential memory)
    {
        if (
            credentials[credentialId].issuer
                == address(0)
        ) {
            revert CredentialNotFound();
        }

        return credentials[credentialId];
    }
}
