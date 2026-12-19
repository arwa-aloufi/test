"""Prepare a final PDF in memory before registering its exact SHA-256."""

from io import BytesIO
from urllib.parse import urlsplit, urlencode, parse_qs
import re
import qrcode
from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.lib.utils import ImageReader
from utils import calculate_document_hash, generate_credential_id, validate_id
from PIL import Image, UnidentifiedImageError
import warnings

META = '/ACRCredentialID'
REGISTRY = '/ACRRegistry'
CHAIN = '/ACRChainID'


def normalize_address(address):
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}', address or '') or int(address, 16) == 0:
        raise ValueError('Expected a nonzero Ethereum address')
    return address.lower()


def reader(data):
    calculate_document_hash(data)
    try:
        r = PdfReader(BytesIO(data))
        if r.is_encrypted:
            raise ValueError('PDF is encrypted. Upload an unencrypted certificate.')
        if not 1 <= len(r.pages) <= 100:
            raise ValueError('PDF must contain 1–100 pages')
    except Exception as exc:
        if isinstance(exc, ValueError) and str(exc).startswith('PDF '):
            raise
        raise ValueError('PDF cannot be parsed') from exc
    return r


def verification_url(base, cid, address):
    parts = urlsplit(base)
    if (
        parts.scheme not in ('http', 'https')
        or not parts.netloc
        or parts.query
        or parts.fragment
        or parts.username
        or parts.password
        or (parts.scheme == 'http' and parts.hostname not in ('127.0.0.1', 'localhost', '::1'))
    ):
        raise ValueError('Configure a valid verification base URL without query or fragment')
    return (
        base
        + '?'
        + urlencode(
            {'cid': validate_id(cid), 'registry': normalize_address(address), 'chain': '11155111'}
        )
    )


def parse_lookup(value, address, base='http://127.0.0.1:8501/'):
    value = value.strip()
    if len(value) > 4096:
        raise ValueError('QR reference is too long')
    if value.startswith('0x'):
        return validate_id(value)
    p = urlsplit(value)
    trusted = urlsplit(base)
    if (
        p.scheme not in ('http', 'https')
        or not p.netloc
        or p.username
        or p.password
        or p.fragment
        or (p.scheme, p.netloc.lower(), p.path.rstrip('/'))
        != (trusted.scheme, trusted.netloc.lower(), trusted.path.rstrip('/'))
    ):
        raise ValueError('Expected a credential ID or QR verification URL')
    q = parse_qs(p.query, keep_blank_values=True, max_num_fields=6)
    if (
        set(q) != {'registry', 'chain', 'cid'}
        or len(q.get('registry', [])) != 1
        or normalize_address(q['registry'][0]) != normalize_address(address)
        or q.get('chain') != ['11155111']
        or len(q.get('cid', [])) != 1
    ):
        raise ValueError('QR belongs to a different registry/network or is malformed')
    return validate_id(q['cid'][0])


def embedded_id(data, address):
    meta = reader(data).metadata or {}
    if META not in meta:
        if REGISTRY in meta or CHAIN in meta:
            raise ValueError('PDF has incomplete registry metadata; its credential ID is missing')
        return None
    if (
        normalize_address(str(meta.get(REGISTRY, ''))) != normalize_address(address)
        or meta.get(CHAIN) != '11155111'
    ):
        raise ValueError('PDF belongs to a different registry/network')
    return validate_id(str(meta[META]))


def prepare_pdf(data, address, base, credential_id=None):
    r = reader(data)
    if META in (r.metadata or {}):
        raise ValueError(
            'PDF already contains a registry ID; use the original source or retry the exact prepared PDF'
        )
    if len(r.pages) >= 100:
        raise ValueError('PDF source must have at most 99 pages to allow the verification appendix')
    cid = validate_id(credential_id) if credential_id else generate_credential_id()
    url = verification_url(base, cid, address)
    image = qrcode.make(url).convert('RGB')
    buf = BytesIO()
    c = canvas.Canvas(buf, pagesize=A4, invariant=1)
    w, h = A4
    c.setFillColorRGB(0.08, 0.24, 0.20)
    c.rect(0, h - 155, w, 155, fill=1, stroke=0)
    c.setFillColorRGB(1, 1, 1)
    c.setFont('Helvetica-Bold', 22)
    c.drawString(45, h - 75, 'Academic Credentials Registry')
    c.setFont('Helvetica', 12)
    c.drawString(45, h - 103, 'Blockchain verification appendix')
    c.setFillColorRGB(0.08, 0.24, 0.20)
    c.drawImage(ImageReader(image), (w - 230) / 2, h - 410, 230, 230)
    c.setFont('Helvetica-Bold', 13)
    c.drawCentredString(w / 2, h - 435, 'Scan to check the credential record')
    c.setFont('Helvetica', 10)
    c.drawString(45, h - 480, 'Credential ID:')
    c.setFont('Courier', 9)
    c.drawString(45, h - 497, cid)
    c.setFont('Helvetica', 10)
    c.drawString(45, h - 525, 'Registry: ' + normalize_address(address))
    c.drawString(45, h - 545, 'Network: Ethereum Sepolia (11155111)')
    c.drawString(45, h - 585, 'For full integrity verification, upload this exact complete PDF.')
    c.drawString(45, h - 603, 'QR / ID lookup checks the record only, not document contents.')
    c.drawString(45, h - 635, 'Educational demonstration. Registration must be confirmed on-chain.')
    c.showPage()
    c.save()
    buf.seek(0)
    writer = PdfWriter()
    writer.append(r, import_outline=False)
    writer.append(PdfReader(buf), import_outline=False)
    writer.add_metadata({str(k): str(v) for k, v in (r.metadata or {}).items() if v is not None})
    writer.add_metadata({META: cid, REGISTRY: normalize_address(address), CHAIN: '11155111'})
    out = BytesIO()
    writer.write(out)
    final = out.getvalue()
    return {'id': cid, 'hash': calculate_document_hash(final), 'pdf': final, 'url': url}


def prepare_or_reuse(data, address, base, cache):
    """Never rewrite an already prepared PDF; reuse identical source in this session."""
    address = normalize_address(address)
    digest = calculate_document_hash(data)
    cid = embedded_id(data, address)
    if cid:
        return {'id': cid, 'hash': digest, 'pdf': data, 'url': verification_url(base, cid, address)}
    key = (address, digest)
    if key not in cache:
        cache[key] = prepare_pdf(data, address, base)
    return cache[key]


def decode_qr_image(data):
    if len(data) > 10 * 1024 * 1024:
        raise ValueError('QR image exceeds 10 MiB')
    # Check compressed image dimensions BEFORE OpenCV allocates the pixel buffer.
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(BytesIO(data)) as image:
                if image.format not in ('PNG', 'JPEG') or image.width * image.height > 25_000_000:
                    raise ValueError('QR image must be PNG/JPEG and at most 25 megapixels')
                image.verify()
    except (
        UnidentifiedImageError,
        OSError,
        Image.DecompressionBombError,
        Image.DecompressionBombWarning,
    ) as exc:
        raise ValueError('Expected a readable QR image within the pixel limit') from exc
    import cv2
    import numpy as np

    img = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_GRAYSCALE)
    if img is None or img.size > 25_000_000:
        raise ValueError('Expected a readable QR image')
    value, _, _ = cv2.QRCodeDetector().detectAndDecode(img)
    if not value:
        # OpenCV can miss dense QR symbols at particular pixel sizes.
        for size in (480, 720, 960, 360):
            scale = size / max(img.shape)
            resized = cv2.resize(img, None, fx=scale, fy=scale, interpolation=cv2.INTER_NEAREST)
            value, _, _ = cv2.QRCodeDetector().detectAndDecode(resized)
            if value:
                break
    if not value:
        raise ValueError('No readable QR code found')
    return value
