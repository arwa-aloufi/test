"""Session-scoped wallet ownership proofs, checked independently by Python."""

import secrets
import time
import re

from eth_account import Account
from eth_account.messages import encode_defunct

import blockchain as bc
from pdf_tools import normalize_address


def new_challenge(role, registry):
    if role not in ('admin', 'issuer'):
        raise ValueError('Wallet role is invalid')
    registry = normalize_address(registry)
    token = secrets.token_hex(32)
    expires = int(time.time()) + 900
    purpose = (
        'manage university authorization'
        if role == 'admin'
        else 'prepare and manage academic certificates'
    )
    message = (
        f'Academic Credentials Registry\nVerify wallet ownership to {purpose}.\n'
        'This gas-free message does not authorize a blockchain transaction.\n'
        f'Network: Ethereum Sepolia (11155111)\nRegistry: {registry}\n'
        f'Role: {role}\nSession challenge: {token}\nExpires (Unix UTC): {expires}'
    )
    return dict(token=token, registry=registry, role=role, expires=expires, message=message)


def verify_proof(challenge, proof, expected_account=None):
    """Never accept a browser-supplied role or a public address as authentication."""
    if challenge['expires'] <= time.time() or challenge['registry'] != normalize_address(
        bc.configured_address()
    ):
        raise ValueError(
            'Wallet verification expired or the registry changed. Connect and verify again.'
        )
    if (
        not isinstance(proof, dict)
        or proof.get('token') != challenge['token']
        or proof.get('chain') != '0xaa36a7'
    ):
        raise ValueError('Wallet verification response is stale or invalid')
    signature = proof.get('signature')
    if (
        not isinstance(signature, str)
        or len(signature) != 132
        or not re.fullmatch(r'0x[0-9a-fA-F]{130}', signature)
    ):
        raise ValueError('Wallet ownership signature is invalid. Connect and verify again.')
    try:
        account = normalize_address(proof.get('account'))
        recovered = Account.recover_message(
            encode_defunct(text=challenge['message']), signature=signature
        )
    except Exception:
        raise ValueError(
            'Wallet ownership signature is invalid. Connect and verify again.'
        ) from None
    if normalize_address(recovered) != account:
        raise ValueError('Wallet ownership signature does not match the connected account')
    if expected_account and account != normalize_address(expected_account):
        raise ValueError('Wallet must be the original issuing university')
    allowed = (
        normalize_address(bc.get_admin()) == account
        if challenge['role'] == 'admin'
        else bc.is_issuer(account)
    )
    if not allowed:
        raise ValueError(
            'Wallet is not the registry administrator'
            if challenge['role'] == 'admin'
            else 'Wallet is not an authorized university'
        )
    return account
