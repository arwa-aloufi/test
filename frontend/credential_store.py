"""Permanent certificate identity and exact PDF retention; no separate database/server.

Raw student IDs and certificate references are never written to this index.
The private directory must be backed up with the application's existing records.
"""

import hashlib
import json
import os
import tempfile
import time
import unicodedata
from contextlib import contextmanager
from pathlib import Path

import blockchain as bc
from pdf_tools import embedded_id, normalize_address, prepare_pdf, reader, verification_url
from utils import calculate_document_hash, validate_id
from certificate_fields import extract_certificate_fields

ROOT = Path(__file__).resolve().parents[1]


class CredentialStoreError(ValueError):
    pass


def normalized_reference(value):
    if not isinstance(value, str) or not value.strip() or len(value) > 128:
        raise CredentialStoreError(
            'Credential identity requires a student ID and certificate reference number (up to 128 characters each).'
        )
    return ' '.join(unicodedata.normalize('NFKC', value).casefold().split())


def identity_key(registry, issuer, student_id, qualification):
    fields = [
        'ACR/certificate-identity/v1',
        11155111,
        normalize_address(registry),
        normalize_address(issuer),
        normalized_reference(student_id),
        normalized_reference(qualification),
    ]
    return hashlib.sha256(
        json.dumps(fields, ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    ).hexdigest()


def document_fingerprint(data, registry):
    """Supplement the permanent reference with metadata-insensitive content matching.

    This is not semantic/OCR identity. The permanent student/qualification key is
    authoritative when an edited/re-exported copy changes extracted page content.
    """
    document = reader(data)
    cid = embedded_id(data, registry)
    pages = list(document.pages)
    if cid:
        appendix = pages[-1].extract_text() or ''
        if 'Blockchain verification appendix' not in appendix or cid not in appendix:
            raise CredentialStoreError(
                'PDF credential metadata has no matching verification appendix.'
            )
        pages = pages[:-1]
    elif any('Blockchain verification appendix' in (page.extract_text() or '') for page in pages):
        raise CredentialStoreError(
            'PDF contains a registry appendix but its identifier was removed. A new ID is blocked.'
        )
    if not pages:
        raise CredentialStoreError('PDF has no original certificate pages.')
    digest = hashlib.sha256(b'ACR/document-content/v1\0')
    for page in pages:
        text = ' '.join(unicodedata.normalize('NFKC', page.extract_text() or '').split())
        digest.update(
            json.dumps([list(map(str, page.mediabox)), text], ensure_ascii=False).encode('utf-8')
        )
        images = list(page.images)
        for image in images:
            if image.image.width * image.image.height > 25_000_000:
                raise CredentialStoreError('PDF image exceeds the supported pixel limit.')
            pixels = image.image.convert('RGB')
            digest.update(str(pixels.size).encode('ascii'))
            digest.update(pixels.tobytes())
        if not text and not images:
            contents = page.get_contents()
            digest.update(contents.get_data() if contents else b'')
    fields = document.get_form_text_fields() or {}
    digest.update(
        json.dumps(fields, sort_keys=True, ensure_ascii=False, default=str).encode('utf-8')
    )
    return digest.hexdigest()


def _atomic_write(path, data):
    descriptor, temporary = tempfile.mkstemp(prefix='.writing-', dir=path.parent)
    try:
        with os.fdopen(descriptor, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


class CredentialStore:
    def __init__(self, directory=None):
        self.directory = Path(
            directory
            or bc.setting('ACR_DOCUMENT_STORE')
            or ROOT / 'private-certificates' / 'issuance-store'
        )

    @contextmanager
    def _locked(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        with (self.directory / '.lock').open('a+b') as lock:
            if lock.seek(0, os.SEEK_END) == 0:
                lock.write(b'\0')
                lock.flush()
            deadline = time.monotonic() + 20
            while True:
                try:
                    lock.seek(0)
                    if os.name == 'nt':
                        import msvcrt

                        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
                    else:
                        import fcntl

                        fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except OSError:
                    if time.monotonic() >= deadline:
                        raise CredentialStoreError(
                            'Credential registry is busy. Retry without changing the document identity.'
                        ) from None
                    time.sleep(0.05)
            try:
                path = self.directory / 'index.json'
                marker = self.directory / '.initialized'
                if not path.exists():
                    if marker.exists() or any(self.directory.glob('*.pdf')):
                        raise CredentialStoreError(
                            'Credential registry index is missing. Restore its backup; new IDs are blocked.'
                        )
                    index = dict(version=1, identities={}, documents={}, credentials={})
                    self._save(index)
                else:
                    try:
                        index = json.loads(path.read_text(encoding='utf-8'))
                        if index.get('version') != 1 or any(
                            not isinstance(index.get(key), dict)
                            for key in ('identities', 'documents', 'credentials')
                        ):
                            raise ValueError
                    except (ValueError, OSError, AttributeError):
                        raise CredentialStoreError(
                            'Credential registry index is damaged. Restore its backup; new IDs are blocked.'
                        ) from None
                marker.touch(exist_ok=True)
                yield index
            finally:
                lock.seek(0)
                if os.name == 'nt':
                    msvcrt.locking(lock.fileno(), msvcrt.LK_UNLCK, 1)
                else:
                    fcntl.flock(lock.fileno(), fcntl.LOCK_UN)

    def _save(self, index):
        _atomic_write(
            self.directory / 'index.json', json.dumps(index, sort_keys=True).encode('utf-8')
        )

    def existing_id(self, key, data=None, registry=None):
        with self._locked() as index:
            key = index.get('aliases', {}).get(key, key)
            record = index['identities'].get(key)
            if not record and data is not None:
                claimed = index['documents'].get(
                    normalize_address(registry) + ':' + document_fingerprint(data, registry)
                )
                record = index['identities'].get(claimed)
            return record['id'] if record else None

    def prepare(
        self,
        data,
        registry,
        base,
        issuer,
        student_id,
        qualification,
        existing_record=None,
        extracted_identity=False,
    ):
        if extracted_identity:
            fields = extract_certificate_fields(data)
            if normalized_reference(fields['student_id']) != normalized_reference(
                student_id
            ) or normalized_reference(fields['reference_number']) != normalized_reference(
                qualification
            ):
                raise CredentialStoreError(
                    'PDF extracted identity does not match the issuance request.'
                )
        key = identity_key(registry, issuer, student_id, qualification)
        source_hash = calculate_document_hash(data)
        cid = embedded_id(data, registry)
        fingerprint = document_fingerprint(data, registry)
        candidate = None
        document_key = normalize_address(registry) + ':' + fingerprint
        if existing_record and normalize_address(existing_record['issuer']) != normalize_address(
            issuer
        ):
            raise CredentialStoreError(
                'Wallet must be the original issuing university for this registered certificate.'
            )
        with self._locked() as index:
            aliases = index.setdefault('aliases', {})
            key = aliases.get(key, key)
            claimed = index['documents'].get(document_key)
            if claimed and claimed != key:
                previous = index['identities'].get(claimed)
                if (
                    not extracted_identity
                    or key in index['identities']
                    or not previous
                    or previous['issuer'] != normalize_address(issuer)
                ):
                    raise CredentialStoreError(
                        'Credential document is already assigned to another student/reference identity. A second ID is blocked.'
                    )
                # Read-only extraction can correct the earlier manual-reference mapping
                # only for the exact same content/issuer, preserving its canonical ID.
                aliases[key] = claimed
                key = claimed
                self._save(index)
            record = index['identities'].get(key)
            if record:
                validate_id(record['id'])
                if record['document'] != fingerprint:
                    raise CredentialStoreError(
                        'Credential already exists for this university, student and certificate reference. Edited copies cannot receive another ID. Use the original saved certificate.'
                    )
                if cid and cid != record['id']:
                    raise CredentialStoreError(
                        'Credential identity already has a different permanent ID. A second ID is blocked.'
                    )
                blob = self.directory / (record['id'][2:] + '.pdf')
                if not blob.exists() and record.get('hash'):
                    raise CredentialStoreError(
                        'Credential PDF is missing. Restore the saved certificate backup; recreation is blocked.'
                    )
                if blob.exists():
                    final = blob.read_bytes()
                    if (
                        record.get('hash') and calculate_document_hash(final) != record['hash']
                    ) or embedded_id(final, registry) != record['id']:
                        raise CredentialStoreError(
                            'Credential PDF does not match the permanent registry. Restore its backup.'
                        )
                    if cid and source_hash != calculate_document_hash(final):
                        raise CredentialStoreError(
                            'Credential PDF was modified after preparation. Use the original saved certificate; no new ID is allowed.'
                        )
                    if (
                        existing_record
                        and calculate_document_hash(final)
                        != existing_record['documentHash'].lower()
                    ):
                        raise CredentialStoreError(
                            'Credential PDF does not match the registered fingerprint. A new ID is blocked.'
                        )
                    if not record.get('hash'):
                        record['hash'] = calculate_document_hash(final)
                        self._save(index)
                    return self._result(key, record, final)
            else:
                # Same key always derives the same new ID, even on independent installs.
                # Existing prepared PDFs retain their original (possibly legacy) ID.
                selected = cid or '0x' + key
                if selected in index['credentials'] and index['credentials'][selected] != key:
                    raise CredentialStoreError(
                        'Credential ID is already assigned to another identity.'
                    )
                if existing_record:
                    candidate = (
                        data
                        if cid
                        else prepare_pdf(data, registry, base, credential_id=selected)['pdf']
                    )
                    if (
                        calculate_document_hash(candidate)
                        != existing_record['documentHash'].lower()
                    ):
                        raise CredentialStoreError(
                            'Credential file does not match the already registered certificate. Upload the original registered PDF; a new ID is blocked.'
                        )
                record = dict(
                    id=selected,
                    issuer=normalize_address(issuer),
                    registry=normalize_address(registry),
                    document=fingerprint,
                    source_hash=source_hash,
                    base=base,
                    hash=None,
                    request=None,
                    transaction=None,
                    state='reserved',
                )
                index['identities'][key] = record
                index['documents'][document_key] = key
                index['credentials'][selected] = key
                # Reserve permanently BEFORE PDF creation, including failed/rejected attempts.
                self._save(index)
            if existing_record and candidate is None:
                candidate = (
                    data
                    if cid
                    else prepare_pdf(data, registry, record['base'], credential_id=record['id'])[
                        'pdf'
                    ]
                )
                if calculate_document_hash(candidate) != existing_record['documentHash'].lower():
                    raise CredentialStoreError(
                        'Credential file does not match the registered fingerprint. A new ID is blocked.'
                    )
            final = (
                candidate
                if existing_record
                else (
                    data
                    if cid
                    else prepare_pdf(data, registry, record['base'], credential_id=record['id'])[
                        'pdf'
                    ]
                )
            )
            record['hash'] = calculate_document_hash(final)
            _atomic_write(self.directory / (record['id'][2:] + '.pdf'), final)
            self._save(index)
            return self._result(key, record, final)

    @staticmethod
    def _result(key, record, data):
        return dict(
            identity=key,
            id=record['id'],
            hash=record['hash'],
            pdf=data,
            url=verification_url(record['base'], record['id'], record['registry']),
            request=record.get('request'),
            transaction=record.get('transaction'),
            state=record['state'],
            issuer=record['issuer'],
        )

    def claim(self, key, request):
        with self._locked() as index:
            record = index['identities'][key]
            if record['transaction']:
                raise CredentialStoreError(
                    'Credential already has a submitted transaction. Check confirmation before retrying.'
                )
            if record['request'] and record['request'] != request:
                raise CredentialStoreError(
                    'Credential issuance is already open in another session. Resume or cancel the original request; no second issuance is allowed.'
                )
            record['request'] = request
            record['state'] = 'awaiting_signature'
            self._save(index)

    def submitted(self, key, request, transaction):
        with self._locked() as index:
            record = index['identities'][key]
            if record['request'] != request or (
                record['transaction'] and record['transaction'] != transaction
            ):
                raise CredentialStoreError(
                    'Credential transaction does not match the active request.'
                )
            record['transaction'] = transaction
            record['state'] = 'submitted'
            self._save(index)

    def complete(self, key, request, status):
        with self._locked() as index:
            record = index['identities'][key]
            if record['request'] != request:
                raise CredentialStoreError(
                    'Credential request changed; confirmation was not stored.'
                )
            record['state'] = status
            record['request'] = None
            if status == 'reverted':
                record['transaction'] = None
            self._save(index)

    def cancel(self, key, request):
        with self._locked() as index:
            record = index['identities'][key]
            if record['transaction'] or record['request'] != request:
                raise CredentialStoreError(
                    'Credential request cannot be cancelled while a transaction may be submitted.'
                )
            record['request'] = None
            record['state'] = 'reserved'
            self._save(index)
