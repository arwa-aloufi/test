"""Read-only Sepolia access and independent wallet transaction validation."""

import json
import os
from pathlib import Path

from dotenv import dotenv_values
from eth_abi import decode, encode
from web3 import Web3
from web3.exceptions import TransactionNotFound

ROOT = Path(__file__).resolve().parents[1]
CHAIN_ID = 11155111
REGISTRY_ADDRESS = '0xC534623B15e4A9fE6E0690E4D56ea619026cCB88'
DELEGATION_MANAGER = '0xdb9B1e94B5b69Df7e401DDbedE43491141047dB3'
ABI_PATH = ROOT / 'frontend' / 'contract_abi.json'
FUNCTIONS = {
    'admin': 'getAdmin',
    'issuer': 'isIssuer',
    'add': 'addIssuer',
    'remove': 'removeIssuer',
    'issue': 'issueCredential',
    'revoke': 'revokeCredential',
    'verify': 'verifyCredential',
}


class RegistryError(ValueError):
    """A safe diagnostic: never include a provider URL or raw RPC exception."""


def setting(name):
    # An explicit shell value (including an empty value) takes precedence.
    return os.environ[name] if name in os.environ else dotenv_values(ROOT / '.env').get(name)


def configured_address():
    address = (setting('CONTRACT_ADDRESS') or '').strip()
    if address and address.lower() != REGISTRY_ADDRESS.lower():
        raise RegistryError('Configure CONTRACT_ADDRESS as ' + REGISTRY_ADDRESS + '; other registries are blocked')
    return address


def load_abi():
    try:
        abi = json.loads(ABI_PATH.read_text(encoding='utf-8'))
        names = {entry.get('name') for entry in abi if entry.get('type') == 'function'}
        if not set(FUNCTIONS.values()).union({'verifyCredential', 'getCredential'}) <= names:
            raise ValueError
        Web3().eth.contract(abi=abi)
        return abi
    except (OSError, ValueError, TypeError, AttributeError) as exc:
        raise RegistryError(
            'Missing or invalid frontend/contract_abi.json. Run npm run compile, then npm run abi.'
        ) from exc


def function_selectors():
    abi = load_abi()
    selectors = {}
    for operation, name in FUNCTIONS.items():
        function = next(
            entry for entry in abi if entry.get('name') == name and entry['type'] == 'function'
        )
        signature = name + '(' + ','.join(arg['type'] for arg in function['inputs']) + ')'
        selectors[operation] = Web3.to_hex(Web3.keccak(text=signature)[:4])
    return selectors


def encode_operation(operation, args):
    if operation not in ('add', 'remove', 'issue', 'revoke'):
        raise RegistryError('Unexpected transaction operation')
    try:
        contract = Web3().eth.contract(abi=load_abi())
        values = (
            [Web3.to_checksum_address(a) for a in args] if operation in ('add', 'remove') else args
        )
        return contract.encode_abi(FUNCTIONS[operation], args=values)
    except RegistryError:
        raise
    except Exception as exc:
        raise RegistryError('Invalid transaction arguments') from exc


def _connection():
    abi = load_abi()
    rpc, address = setting('SEPOLIA_RPC_URL'), configured_address()
    if not rpc or not address:
        raise RegistryError('Configure SEPOLIA_RPC_URL and CONTRACT_ADDRESS in .env')
    try:
        checksum = Web3.to_checksum_address(address)
    except ValueError as exc:
        raise RegistryError('Configure a valid CONTRACT_ADDRESS') from exc
    w3 = Web3(Web3.HTTPProvider(rpc, request_kwargs={'timeout': 20}))
    try:
        if w3.eth.chain_id != CHAIN_ID:
            raise RegistryError(
                'Unexpected chain ID. The application requires Ethereum Sepolia (11155111).'
            )
        if not w3.eth.get_code(checksum):
            raise RegistryError('No contract at configured address on Sepolia')
    except RegistryError:
        raise
    except Exception:
        raise RegistryError(
            'Blockchain connection failed. Check the Sepolia RPC configuration and try again.'
        ) from None
    return w3, w3.eth.contract(address=checksum, abi=abi), False


def _read(name, *args):
    _, contract, _ = _connection()
    try:
        return getattr(contract.functions, name)(*args).call()
    except Exception:
        raise RegistryError(
            'Blockchain read failed. The record could not be checked; this is not a Not Found result.'
        ) from None


def get_admin():
    return _read('getAdmin')


def is_issuer(address):
    return _read('isIssuer', Web3.to_checksum_address(address))


def verify_credential(credential_id, document_hash):
    result = _read('verifyCredential', credential_id, document_hash)
    if result not in (0, 1, 2, 3):
        raise RegistryError('Unexpected verification result from the registry')
    return result


def get_credential(credential_id):
    values = _read('getCredential', credential_id)
    record = dict(zip(['documentHash', 'issuer', 'issuedAt', 'revokedAt', 'status'], values))
    record['documentHash'] = Web3.to_hex(record['documentHash'])
    return record


def lookup_record(credential_id):
    # Zero hashes cannot be issued. RPC errors propagate instead of becoming absent records.
    if verify_credential(credential_id, '0x' + '0' * 64) == 0:
        return None
    return get_credential(credential_id)


def delegated_call_matches(tx_input, registry, calldata):
    """Accept only one strict, zero-value MetaMask execution of the exact request.

    MetaMask redeemDelegations uses bytes[], bytes32[], bytes[]. The supported
    single-call mode packs target (20 bytes), value (32 bytes), then calldata.
    See MetaMask/delegation-framework, documents/DelegationManager.md.
    """
    types = ['bytes[]', 'bytes32[]', 'bytes[]']
    raw = bytes(tx_input)
    if raw[:4] != Web3.keccak(text='redeemDelegations(bytes[],bytes32[],bytes[])')[:4]:
        return False
    try:
        contexts, modes, executions = decode(types, raw[4:])
        if encode(types, [contexts, modes, executions]) != raw[4:]:
            return False
        expected = bytes.fromhex(registry[2:]) + bytes(32) + bytes.fromhex(calldata[2:])
        return (
            len(contexts) == len(modes) == len(executions) == 1
            and modes[0] == bytes(32)
            and executions[0] == expected
        )
    except Exception:
        # ABI decoding failures are untrusted input, never a successful match.
        return False


def registry_event_matches(receipt, registry, account, calldata):
    """A successful wrapper receipt alone does not prove the registry changed."""
    contract = Web3().eth.contract(abi=load_abi())
    function, args = contract.decode_function_input(calldata)
    if function.fn_name in ('addIssuer', 'removeIssuer'):
        event_name = 'IssuerAdded' if function.fn_name == 'addIssuer' else 'IssuerRemoved'
        expected = {'issuer': Web3.to_checksum_address(args['issuer'])}
    elif function.fn_name == 'issueCredential':
        event_name = 'CredentialIssued'
        expected = {**args, 'issuer': Web3.to_checksum_address(account)}
    elif function.fn_name == 'revokeCredential':
        event_name = 'CredentialRevoked'
        expected = {**args, 'issuer': Web3.to_checksum_address(account)}
    else:
        return False
    for log in receipt.get('logs', []):
        if log['address'].lower() != registry.lower():
            continue
        try:
            event = getattr(contract.events, event_name)().process_log(log)
            if all(event['args'][key] == value for key, value in expected.items()):
                return True
        except Exception:
            continue
    return False


def check_transaction(tx_hash, account, calldata):
    """A hash from the browser is untrusted until receipt AND transaction match."""
    w3, contract, _ = _connection()
    try:
        tx = w3.eth.get_transaction(tx_hash)
    except TransactionNotFound:
        return 'unavailable'
    except Exception:
        raise RegistryError(
            'Transaction confirmation unavailable. Keep the hash and check again.'
        ) from None
    delegated = (
        bool(tx.get('to'))
        and tx['to'].lower() == DELEGATION_MANAGER.lower()
        and delegated_call_matches(tx['input'], contract.address, calldata)
    )
    if not delegated and (not tx.get('to') or tx['to'].lower() != contract.address.lower()):
        raise RegistryError(
            'Unexpected transaction destination. Expected ' + contract.address
            + '; received ' + (tx.get('to') or 'contract creation')
            + '. This transaction is not accepted as a registry operation.'
        )
    if (
        tx['from'].lower() != account.lower()
        or (not delegated and Web3.to_hex(tx['input']).lower() != calldata.lower())
        or int(tx['value']) != 0
        or int(tx.get('chainId', 0)) != CHAIN_ID
    ):
        raise RegistryError('Unexpected transaction destination, signer, chain, value or calldata')
    try:
        receipt = w3.eth.get_transaction_receipt(tx_hash)
    except TransactionNotFound:
        return 'pending'
    except Exception:
        raise RegistryError(
            'Transaction confirmation unavailable. Keep the hash and check again.'
        ) from None
    if (
        Web3.to_hex(receipt['transactionHash']).lower() != tx_hash.lower()
        or not receipt.get('blockNumber')
        or not receipt.get('blockHash')
    ):
        raise RegistryError('Unexpected or unmined transaction receipt')
    if receipt['status'] != 1:
        return 'reverted'
    if delegated and not registry_event_matches(receipt, contract.address, account, calldata):
        raise RegistryError('Unexpected delegated transaction: matching registry event was not found')
    return 'confirmed'


def confirm_operation(intent):
    """Confirm expected state separately from receipt success, for every write."""
    operation, args = intent['operation'], intent['args']
    if operation in ('add', 'remove'):
        if is_issuer(args[0]) != (operation == 'add'):
            raise RegistryError('Unexpected university authorization state after confirmation')
    else:
        record = get_credential(args[0])
        if record['issuer'].lower() != intent['account'].lower():
            raise RegistryError('Unexpected credential issuer after confirmation')
        if operation == 'issue':
            if record['documentHash'].lower() != args[1].lower() or record['status'] != 1:
                raise RegistryError('Unexpected issuance hash or status after confirmation')
        elif record['status'] != 2 or not record['revokedAt']:
            raise RegistryError('Unexpected revocation state after confirmation')
