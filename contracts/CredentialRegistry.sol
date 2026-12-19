// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import "./CredentialRevocation.sol";
contract CredentialRegistry is CredentialRevocation {
    constructor() { admin = msg.sender; emit AdminInitialized(msg.sender); }
}
