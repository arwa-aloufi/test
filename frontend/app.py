"""One Streamlit workspace. Public reads; browser-wallet signing on demand."""

from datetime import datetime, timezone
from re import fullmatch
from urllib.parse import urlencode
from uuid import uuid4
import time

import streamlit as st
import blockchain as bc
import wallet_component as wc
import wallet_auth as wa
from pdf_tools import embedded_id, parse_lookup, decode_qr_image, normalize_address
from credential_store import CredentialStore, identity_key
from certificate_fields import extract_certificate_fields
from utils import calculate_document_hash, validate_id
from ui import apply_style, hero, page_heading, render_sidebar, steps, note

MESSAGES = {
    0: 'Certificate Not Found',
    1: 'Document Hash Mismatch',
    2: 'Certificate Revoked',
    3: 'Valid Certificate',
}
SECTIONS = ['Verify Certificate', 'Manage Universities', 'Issue Certificate', 'Revoke Certificate']


def base_url():
    return bc.setting('VERIFICATION_BASE_URL') or 'http://127.0.0.1:8501/'


def show_record(cid, record):
    with st.container(border=True):
        st.subheader('Credential record')
        st.caption('CREDENTIAL ID')
        st.code(cid, language=None)
        st.caption('ISSUING UNIVERSITY')
        st.code(record['issuer'], language=None)
        st.caption('REGISTERED SHA-256')
        st.code(record['documentHash'], language=None)
        columns = st.columns(2)
        for column, label, key in (
            (columns[0], 'Issued', 'issuedAt'),
            (columns[1], 'Revoked', 'revokedAt'),
        ):
            timestamp = record.get(key)
            value = (
                datetime.fromtimestamp(timestamp, timezone.utc).strftime('%d %b %Y · %H:%M UTC')
                if timestamp
                else '—'
            )
            column.metric(label, value)
        st.caption('Ethereum Sepolia · Chain ID 11155111')
        st.link_button(
            'Registry on Etherscan ↗',
            'https://sepolia.etherscan.io/address/' + normalize_address(bc.configured_address()),
        )
        with st.expander('View full blockchain record'):
            st.json(record)


def status_lookup(cid):
    record = bc.lookup_record(cid)
    if record is None:
        st.warning('Certificate Not Found')
        return
    if record['status'] == 1:
        st.success('Active Credential Record')
        st.write('The credential exists and is currently active.')
    elif record['status'] == 2:
        st.warning('Revoked Credential Record')
    else:
        raise bc.RegistryError('Unexpected credential status')
    st.info(
        'PDF integrity has not been verified. Upload the complete PDF for full document verification.'
    )
    show_record(cid, record)


def verify_page():
    hero()
    main, guide = st.columns([1.65, 1], gap='large')
    with main, st.container(border=True):
        page_heading(
            '01 / VERIFY',
            'Check a certificate',
            'Upload the exact registered PDF, or look up a credential record.',
        )
        query = st.query_params
        method = st.radio(
            'Verification method',
            ['PDF — Full Verification', 'QR / ID — Record Lookup'],
            index=1 if query.get('cid') else 0,
        )
        address = bc.configured_address()
        if method == 'QR / ID — Record Lookup':
            # Preserve every query value so duplicate/malformed references are rejected.
            reference = (
                base_url()
                + '?'
                + urlencode([(key, value) for key in query for value in query.get_all(key)])
                if query
                else ''
            )
            raw = st.text_input('Credential ID or QR URL', value=reference)
            image = st.file_uploader('Or upload QR image', type=['png', 'jpg', 'jpeg'])
            if st.button('Check record', type='primary'):
                status_lookup(
                    parse_lookup(
                        decode_qr_image(image.getvalue()) if image else raw, address, base_url()
                    )
                )
        else:
            pdf = st.file_uploader(
                'Certificate PDF', type=['pdf'], help='Exact registered PDF, up to 10 MiB.'
            )
            if st.button('Verify certificate', type='primary', use_container_width=True):
                if pdf is None:
                    raise ValueError('Upload a PDF')
                raw = pdf.getvalue()
                cid = embedded_id(raw, address)
                if not cid:
                    raise ValueError(
                        'PDF has no embedded credential ID. Upload the final registered PDF or use QR / ID lookup for record status only.'
                    )
                result = bc.verify_credential(cid, calculate_document_hash(raw))
                (st.success if result == 3 else st.warning)(MESSAGES[result])
                if result == 3:
                    st.write('The exact PDF matches an active registered credential.')
                if result != 0:
                    show_record(cid, bc.get_credential(cid))
    with guide:
        steps(
            'Confidence in every check',
            [
                ('Upload the final PDF', 'Its embedded ID is extracted automatically.'),
                ('Check the fingerprint', 'Even a small edit changes the SHA-256 hash.'),
                (
                    'Review the result',
                    'QR / ID checks the record only; full PDF verification checks the file.',
                ),
            ],
        )
        note(
            'Your document stays off-chain',
            'The PDF is processed in memory by this application. Only its fingerprint is compared with the blockchain.',
        )
        with st.expander('What does a valid result mean?'):
            st.write(
                'The exact bytes match an active registered credential. This does not independently establish that a student earned a qualification.'
            )


def new_intent(operation, args, role, expected_account=None, action=None, identity=None):
    if st.session_state.get('intent'):
        raise ValueError('Resolve the existing transaction request first')
    token = action['token'] if action else uuid4().hex
    intent = dict(
        token=token,
        section=section,
        registry=normalize_address(bc.configured_address()),
        expected_account=expected_account,
        operation=operation,
        args=args,
        role=role,
        calldata=bc.encode_operation(operation, args),
    )
    if identity:
        CredentialStore().claim(identity, token)
        intent.update(identity=identity, component_key='issuance_' + token, resume_issue=True)
    st.session_state.intent = intent
    st.session_state.pop('submitted_tx', None)
    st.session_state.pop('last_transaction', None)
    st.rerun()


def wallet_gate(role, expected_account=None):
    registry = normalize_address(bc.configured_address())
    challenges = st.session_state.setdefault('wallet_challenges', {})
    challenge = challenges.get(role)
    if not challenge or challenge['registry'] != registry or challenge['expires'] <= time.time():
        challenge = challenges[role] = wa.new_challenge(role, registry)
    st.subheader('1. Connect and verify your wallet')
    st.caption(
        'Use the registry administrator wallet.'
        if role == 'admin'
        else 'Use an authorized university wallet.'
    )
    st.caption('Sepolia registry: ' + registry)
    proof = wc.connect(challenge)
    if not proof:
        st.info(
            'Connect your wallet and approve the gas-free ownership message. Permission is checked before this workflow unlocks.'
        )
        return None
    try:
        account = wa.verify_proof(challenge, proof, expected_account)
    except ValueError as exc:
        st.error(str(exc))
        return None
    st.caption(
        'Verified ' + ('administrator' if role == 'admin' else 'university') + ' · ' + account
    )
    if st.button('Disconnect workspace wallet', key='disconnect_' + role):
        challenges.pop(role, None)
        st.rerun()
    return account


def universities_page():
    page_heading(
        'REGISTRY / UNIVERSITIES',
        'Trusted institutions.',
        'Check, authorize or remove university wallets.',
        large=True,
    )
    with st.container(border=True):
        action = st.radio('Action', ['Check', 'Authorize', 'Remove'], horizontal=True)
        account = None
        if action != 'Check':
            account = wallet_gate('admin')
            if not account:
                return
            st.subheader(
                '2. ' + ('Authorize' if action == 'Authorize' else 'Remove') + ' a university'
            )
        address = st.text_input('University wallet address', placeholder='0x…')
        if st.button('Continue', type='primary'):
            address = normalize_address(address.strip())
            authorized = bc.is_issuer(address)
            if action == 'Check':
                (st.success if authorized else st.info)(
                    'Authorized University' if authorized else 'University Not Authorized'
                )
            elif authorized == (action == 'Authorize'):
                st.info(
                    'University already authorized. No transaction needed.'
                    if authorized
                    else 'University is not authorized. No removal needed.'
                )
            else:
                new_intent(
                    'add' if action == 'Authorize' else 'remove', [address], 'admin', account
                )
    note(
        'Administrator access',
        'Only permission changes require MetaMask. Removing a university does not revoke its existing credentials.',
    )


def uploaded_certificate_fields(pdf_bytes, busy):
    """Reuse this session's extracted fields for the same uploaded bytes."""
    if pdf_bytes is not None:
        source_hash = calculate_document_hash(pdf_bytes)
        saved = st.session_state.get('extracted_certificate_fields')
        if not saved or saved['source_hash'] != source_hash:
            fields = extract_certificate_fields(pdf_bytes)
            st.session_state.extracted_certificate_fields = dict(
                source_hash=source_hash, fields=fields
            )
        else:
            fields = saved['fields']
        return fields, source_hash
    if busy:
        fields = st.session_state.get('extracted_certificate_fields', {}).get('fields')
        return fields, None
    return None, None


def start_certificate_issuance(event, action, account, pdf_bytes, fields, registry, identity):
    """Prepare/reuse the certificate, then continue the existing transaction flow."""
    action.pop('error', None)
    if event.get('token') != action['token'] or normalize_address(event.get('account')) != account:
        raise bc.RegistryError('Unexpected issuance request or wallet')
    store = CredentialStore()
    probe = (
        embedded_id(pdf_bytes, registry)
        or store.existing_id(identity, data=pdf_bytes, registry=registry)
        or '0x' + identity
    )
    existing_record = bc.lookup_record(probe)
    prepared = store.prepare(
        pdf_bytes,
        registry,
        base_url(),
        account,
        fields['student_id'],
        fields['reference_number'],
        existing_record=existing_record,
        extracted_identity=True,
    )
    st.session_state.prepared = prepared
    st.session_state.pop('registered', None)
    state = bc.verify_credential(prepared['id'], prepared['hash'])
    if state == 3:
        record = bc.get_credential(prepared['id'])
        if (
            record['documentHash'].lower() != prepared['hash']
            or record['status'] != 1
            or record['issuer'].lower() != account
        ):
            raise bc.RegistryError('Unexpected issuance record')
        st.session_state.registered = {**prepared, 'issuer': account}
        action['error'] = (
            'This certificate is already registered. No second issuance or ID is allowed.'
        )
    elif state == 2:
        action['error'] = 'Certificate Revoked. Its ID is permanent and cannot be reissued.'
    elif state == 1:
        action['error'] = (
            'Credential identity already has a different registered document. A second ID is blocked.'
        )
    elif prepared['transaction']:
        token = prepared['request']
        if not token:
            raise bc.RegistryError(
                'Unexpected confirmed credential missing from blockchain; new issuance is blocked'
            )
        st.session_state.intent = dict(
            token=token,
            section=section,
            registry=normalize_address(registry),
            expected_account=account,
            account=account,
            operation='issue',
            args=[prepared['id'], prepared['hash']],
            role='issuer',
            identity=prepared['identity'],
            calldata=bc.encode_operation('issue', [prepared['id'], prepared['hash']]),
        )
        st.session_state.submitted_tx = prepared['transaction']
    else:
        new_intent(
            'issue',
            [prepared['id'], prepared['hash']],
            'issuer',
            account,
            action,
            prepared['identity'],
        )


def issue_page():
    page_heading(
        'REGISTRY / ISSUANCE',
        'Make achievement verifiable.',
        'Verify your wallet, then issue your certificate in one action.',
        large=True,
    )
    account = wallet_gate('issuer')
    if not account:
        return
    busy = bool(st.session_state.get('intent'))
    with st.container(border=True):
        st.subheader('Issue your certificate')
        pdf = st.file_uploader('Certificate PDF', type=['pdf'], key='issue_upload', disabled=busy)
        st.caption(
            'For an existing certificate, upload its original prepared/registered PDF to retain the existing ID.'
        )
        st.caption(
            'Student ID and certificate reference number are read automatically from the PDF. No manual entry is required.'
        )
        st.caption(
            'Use fictional documents. The exact certificate PDF is retained privately on this computer for recovery. Preparation may invalidate existing PDF digital signatures.'
        )
        action = None
        pdf_bytes = pdf.getvalue() if pdf is not None else None
        fields, source_hash = uploaded_certificate_fields(pdf_bytes, busy)
        if fields:
            columns = st.columns(2)
            columns[0].metric('Detected Student ID', fields['student_id'])
            columns[1].metric('Detected reference number', fields['reference_number'])
        if not busy and pdf is not None and fields:
            student_id = fields['student_id']
            reference_number = fields['reference_number']
            registry = bc.configured_address()
            identity = identity_key(registry, account, student_id, reference_number)
            binding = (identity, source_hash)
            action = st.session_state.get('issue_action')
            if not action or action['binding'] != binding:
                action = dict(token=uuid4().hex, binding=binding, expected_account=account)
                st.session_state.issue_action = action
                st.session_state.pop('prepared', None)
                st.session_state.pop('registered', None)
            event = wc.issue({key: value for key, value in action.items() if key != 'binding'})
            if event:
                try:
                    start_certificate_issuance(
                        event, action, account, pdf_bytes, fields, registry, identity
                    )
                except ValueError as exc:
                    action['error'] = str(exc)
                st.rerun()
        elif not busy:
            st.info(
                'Upload your certificate PDF. Its Student ID and Reference Number will be detected automatically before you click Issue certificate.'
            )
        if action and action.get('error'):
            st.warning(action['error'])
        prepared = (
            st.session_state.get('prepared')
            if busy or action or st.session_state.get('registered')
            else None
        )
        if prepared:
            registered = st.session_state.get('registered')
            if registered and registered['hash'] == prepared['hash']:
                st.success('Confirmed Registered Certificate')
                st.caption('CREDENTIAL ID')
                st.code(prepared['id'], language=None)
                st.download_button(
                    'Download certificate PDF',
                    prepared['pdf'],
                    file_name='credential-' + prepared['id'][2:] + '.pdf',
                    mime='application/pdf',
                )
            elif busy:
                st.caption('Permanent Credential ID - registration awaiting confirmation')
                st.code(prepared['id'], language=None)
                st.caption('Final PDF SHA-256')
                st.code(prepared['hash'], language=None)
            elif action and action.get('error'):
                if prepared.get('request') and not prepared.get('transaction'):
                    checked = st.checkbox(
                        'I checked MetaMask: no signature request or transaction is pending',
                        key='recover_' + prepared['identity'],
                    )
                    if st.button('Recover interrupted issuance', disabled=not checked):
                        CredentialStore().cancel(prepared['identity'], prepared['request'])
                        st.session_state.pop('issue_action', None)
                        st.rerun()
    note(
        'One permanent credential',
        'The same university, detected Student ID and certificate reference number reuse the permanent ID. Missing or conflicting fields block issuance. Existing prepared PDFs retain their exact bytes.',
    )


def revoke_page():
    page_heading(
        'REGISTRY / REVOCATION',
        'Keep the record accurate.',
        'Permanently revoke a credential issued by your university.',
        large=True,
    )
    with st.container(border=True):
        cid = st.text_input('Credential ID', placeholder='0x…')
        if st.button('Load credential record'):
            selected = validate_id(cid)
            record = bc.lookup_record(selected)
            st.session_state.revoke_record = (selected, record)
        loaded = st.session_state.get('revoke_record')
        record = loaded[1] if loaded and loaded[0] == cid.strip().lower() else None
        if loaded and loaded[0] == cid.strip().lower():
            if record is None:
                st.warning('Certificate Not Found')
            else:
                show_record(loaded[0], record)
                if record['status'] == 2:
                    st.warning('Certificate already revoked')
        confirm = st.checkbox('I understand revocation is permanent')
        if st.button(
            'Request revocation signature',
            type='primary',
            disabled=not confirm
            or not record
            or record['status'] != 1
            or bool(st.session_state.get('intent')),
        ):
            selected = validate_id(cid)
            latest = bc.lookup_record(selected)
            if not latest or latest['status'] != 1:
                raise ValueError('Only an active existing credential can be revoked')
            if not bc.is_issuer(latest['issuer']):
                raise ValueError(
                    'Only the original currently authorized issuer can revoke this credential'
                )
            new_intent('revoke', [selected], 'issuer', latest['issuer'].lower())


def finalize_transaction(intent, tx):
    status = bc.check_transaction(tx, intent['account'], intent['calldata'])
    if status == 'pending':
        st.warning('Confirmation pending. Do not submit again.')
        return
    if status == 'unavailable':
        st.warning(
            'Transaction not yet available from this RPC. Confirmation will be checked again; do not submit again.'
        )
        return
    if status == 'confirmed':
        bc.confirm_operation(intent)
        if intent['operation'] == 'issue':
            prepared = st.session_state.get('prepared')
            if not prepared or [prepared['id'], prepared['hash']] != intent['args']:
                raise bc.RegistryError(
                    'Unexpected prepared PDF state. Recover the saved exact PDF and check its record.'
                )
            st.session_state.registered = {**prepared, 'issuer': intent['account']}
        if intent['operation'] == 'revoke':
            st.session_state.pop('revoke_record', None)
            st.session_state.pop('registered', None)
    st.session_state.last_transaction = dict(status=status, hash=tx, section=intent['section'])
    if intent.get('identity'):
        CredentialStore().complete(intent['identity'], intent['token'], status)
    st.session_state.pop('intent', None)
    st.session_state.pop('submitted_tx', None)
    st.rerun()


@st.fragment(run_every='3s')
def issuance_confirmation(intent, tx):
    active = st.session_state.get('intent')
    if not active or active['token'] != intent['token'] or active['section'] != section:
        return
    try:
        finalize_transaction(intent, tx)
    except ValueError as exc:
        st.error(str(exc))
    except Exception:
        st.error('Transaction confirmation unavailable. The saved ID and PDF are preserved.')


def transaction_panel():
    intent = st.session_state.get('intent')
    if not intent:
        return
    if intent['section'] != section:
        st.info(
            'A transaction request is open in '
            + intent['section']
            + '. Return there to continue. Navigation does not sign a transaction.'
        )
        return
    if normalize_address(bc.configured_address()) != intent['registry']:
        raise bc.RegistryError(
            'Unexpected registry configuration change. Restore the original configuration to resolve the pending request.'
        )
    with st.container(border=True):
        st.subheader('Transaction workspace')
        st.caption('Destination contract on Sepolia')
        st.code(intent['registry'], language=None)
        st.caption('MetaMask may use its delegation manager; confirmation checks the exact call and events on this registry.')
        st.caption(f"{intent['operation']} · Ethereum Sepolia · request {intent['token'][:8]}")
        tx = st.session_state.get('submitted_tx')
        if not tx:
            st.info(
                'Approve the issuance transaction in MetaMask to finish.'
                if intent.get('resume_issue')
                else 'Use the wallet button below to approve the transaction.'
            )
            result = wc.sign(intent)
            if result:
                if not isinstance(result, dict) or result.get('token') != intent['token']:
                    raise bc.RegistryError('Unexpected or stale wallet response; it was ignored')
                account = normalize_address(result.get('account'))
                tx = result.get('hash', '')
                if not isinstance(tx, str) or not fullmatch(r'0x[0-9a-fA-F]{64}', tx):
                    raise bc.RegistryError('Unexpected transaction hash')
                if intent['expected_account'] and account != intent['expected_account']:
                    raise bc.RegistryError('Unexpected transaction signer')
                intent['account'] = account
                st.session_state.submitted_tx = tx
                if intent.get('identity'):
                    CredentialStore().submitted(intent['identity'], intent['token'], tx)
                st.rerun()
            checked = st.checkbox(
                'I have checked MetaMask activity; no transaction was submitted or is pending',
                key='cancel_' + intent['token'],
            )
            if st.button('Cancel unsigned request', disabled=not checked):
                if intent.get('identity'):
                    CredentialStore().cancel(intent['identity'], intent['token'])
                st.session_state.pop('intent', None)
                st.rerun()
        else:
            st.warning('Submitted — confirmation has not yet been validated. Do not submit again.')
            st.code(tx, language=None)
            st.link_button('View transaction on Etherscan', 'https://sepolia.etherscan.io/tx/' + tx)
            if intent['operation'] == 'issue':
                issuance_confirmation(intent, tx)
                return
            if st.button('Check transaction confirmation', type='primary'):
                finalize_transaction(intent, tx)


st.set_page_config(page_title='Academic Credentials Registry', page_icon='🎓', layout='wide')
apply_style()
section = render_sidebar(SECTIONS)
try:
    last = st.session_state.get('last_transaction')
    if last and last['section'] == section:
        (st.success if last['status'] == 'confirmed' else st.error)(
            'Last transaction: ' + last['status']
        )
        st.link_button(
            'Last transaction on Etherscan', 'https://sepolia.etherscan.io/tx/' + last['hash']
        )
    {
        'Verify Certificate': verify_page,
        'Manage Universities': universities_page,
        'Issue Certificate': issue_page,
        'Revoke Certificate': revoke_page,
    }[section]()
    transaction_panel()
except ValueError as exc:
    st.error(
        str(exc)
        if str(exc).startswith(
            (
                'Expected',
                'PDF',
                'Upload',
                'Configure',
                'Missing',
                'Unexpected',
                'No contract',
                'Credential',
                'QR',
                'No readable',
                'Wallet',
                'Only',
                'Resolve',
                'Blockchain',
                'Transaction',
                'Invalid transaction',
            )
        )
        else 'Invalid input or configuration'
    )
except Exception:
    st.error(
        'Operation unavailable. Check the application dependencies, Sepolia configuration and MetaMask activity before retrying. No successful result has been confirmed.'
    )
st.markdown(
    '<div class="app-footer"><span>ACADEMIC CREDENTIALS REGISTRY</span><span>Educational demonstration · Use fictional PDFs only</span></div>',
    unsafe_allow_html=True,
)
