// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./CredentialData.sol";
abstract contract CredentialAccess is CredentialData {
    modifier onlyAdmin() { if (msg.sender != admin) revert UnauthorizedAdmin(); _; }
    modifier onlyIssuer() { if (!authorizedIssuers[msg.sender]) revert UnauthorizedIssuer(); _; }
    modifier onlyCredentialIssuer(bytes32 id) {
        if (credentials[id].issuer == address(0))revert CredentialNotFound();
        if (credentials[id].issuer != msg.sender) revert NotOriginalIssuer();
        _;
    }
    function addIssuer(address issuer) external onlyAdmin {
        if (issuer == address(0)) revert ZeroAddress();
        if (authorizedIssuers[issuer]) revert IssuerAlreadyAuthorized();
        authorizedIssuers[issuer] = true;
        emit IssuerAdded(issuer);
    }
    function removeIssuer(address issuer) external onlyAdmin {
        if (issuer == address(0)) revert ZeroAddress();
        if (!authorizedIssuers[issuer]) revert IssuerNotAuthorized();
        authorizedIssuers[issuer] = false;
        emit IssuerRemoved(issuer);
    }
    function isIssuer(address issuer) external view returns (bool) { return authorizedIssuers[issuer]; }
    function getAdmin() external view returns (address) { return admin; }
}
