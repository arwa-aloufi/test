import hashlib
import secrets
import re

MAX_PDF_BYTES = 10 * 1024 * 1024


def calculate_document_hash(pdf_bytes: bytes) -> str:
    if not isinstance(pdf_bytes, bytes) or not pdf_bytes.startswith(b'%PDF-'):
        raise ValueError('Expected PDF file bytes')
    if len(pdf_bytes) > MAX_PDF_BYTES:
        raise ValueError('PDF exceeds 10 MiB')
    return '0x' + hashlib.sha256(pdf_bytes).hexdigest()


def generate_credential_id() -> str:
    while True:
        value = secrets.token_bytes(32)
        if any(value):
            return '0x' + value.hex()


def validate_id(value: str) -> str:
    value = value.strip()
    if not re.fullmatch(r'0x[0-9a-fA-F]{64}', value) or int(value, 16) == 0:
        raise ValueError('Expected a nonzero 32-byte hexadecimal ID')
    return value.lower()
