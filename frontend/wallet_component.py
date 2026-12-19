"""Browser-only signing. Python never receives a private key."""

from pathlib import Path
import streamlit as st
from pdf_tools import normalize_address
import blockchain as bc

HERE = Path(__file__).resolve().parent


def config():
    # Derive signatures from the exported artifact; fail rather than guess an ABI.
    return {
        'address': normalize_address(bc.configured_address()),
        'chain': '0xaa36a7',
        'selectors': bc.function_selectors(),
    }


def renderer():
    # Registration is runtime-owned. A cached callable can outlive that runtime
    # (e.g. separate AppTest sessions) and then refer to an unregistered component.
    return st.components.v2.component(
        'acr_wallet_v8',
        html='<div class="wallet"><button type="button">Connect &amp; sign with MetaMask</button><p role="status" aria-live="polite"></p></div>',
        # Internal newlines distinguish inline CSS from a path/glob in CCv2.
        css='''
        .wallet {font:inherit;color:#153e35}
        .wallet button {background:#176b50;color:white;border:0;border-radius:8px;padding:12px 18px;cursor:pointer}
        .wallet button:disabled {opacity:.5;cursor:default}
        .wallet p {font-size:12px;overflow-wrap:anywhere;margin:8px 0}
        ''',
        js=(HERE / 'wallet.js').read_text(encoding='utf-8'),
    )


def component_data(payload):
    settings = config()
    for key in ('address', 'registry'):
        if payload.get(key) and normalize_address(payload[key]) != settings['address']:
            raise bc.RegistryError('Unexpected registry in wallet request; reconnect to the configured contract')
    if payload.get('chain') and payload['chain'] != settings['chain']:
        raise bc.RegistryError('Unexpected chain in wallet request')
    return {**payload, **settings}


def sign(intent):
    result = renderer()(
        key=intent.get('component_key') or 'sign_' + intent['token'],
        data=component_data(intent),
        default={'tx': None},
        on_tx_change=lambda: None,
    )
    return getattr(result, 'tx', None)


def connect(challenge):
    result = renderer()(
        key='verify_' + challenge['token'],
        data={**component_data(challenge), 'mode': 'verify'},
        default={'wallet': None},
        on_wallet_change=lambda: None,
    )
    return getattr(result, 'wallet', None)


def issue(action):
    result = renderer()(
        key='issuance_' + action['token'],
        data={**component_data(action), 'mode': 'issue_start', 'role': 'issuer'},
        on_prepare_change=lambda: None,
    )
    return getattr(result, 'prepare', None)
