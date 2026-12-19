"""Read certificate identity from labeled PDF text/form fields; never guess IDs."""

import re
import unicodedata

from pdf_tools import reader

STUDENT = (
    r'(?:university\s+)?student[\s_-]*(?:identification[\s_-]*(?:number|no\.?)|id(?:[\s_-]*(?:number|no\.?))?|number|no\.?)'
    r'|university[\s_-]*id|الرقم\s*(?:الجامعي|الأكاديمي)|رقم\s*(?:الطالب|القيد)'
)
REFERENCE = (
    r'(?:certificate[\s_-]*|document[\s_-]*)?(?:reference[\s_-]*(?:number|no\.?|#)|ref\.?[\s_-]*(?:number|no\.?|#))'
    r'|certificate[\s_-]*(?:number|no\.?)|serial[\s_-]*(?:number|no\.?)'
    r'|(?:reference|ref\.?)(?=\s*[:=]|\s*$)'
    r'|الرقم\s*المرجعي|رقم\s*(?:المرجع|الشهادة|الوثيقة)'
)
LABEL = re.compile(
    r'(?<!\w)(?:(?P<student>' + STUDENT + r')|(?P<reference>' + REFERENCE + r'))(?!\w)', re.I
)


class CertificateFieldsError(ValueError):
    pass


def _clean(text):
    value = unicodedata.normalize('NFKC', text)
    value = ''.join(char for char in value if unicodedata.category(char) != 'Cf')
    for dash in '‐‑‒–—−':
        value = value.replace(dash, '-')
    return value


def _identifier(value):
    value = _clean(str(value)).strip().lstrip(':=#').strip()
    value = re.sub(r'\s*([/._-])\s*', r'\1', value)
    pieces = value.split()
    if len(pieces) > 1:
        if not all(piece.isdecimal() for piece in pieces):
            return None
        value = ''.join(pieces)
    if not value or len(value) > 128 or not any(char.isalnum() for char in value):
        return None
    if not all(char.isalnum() or char in '/._-' for char in value):
        return None
    return ''.join(str(unicodedata.decimal(char)) if char.isdecimal() else char for char in value)


def extract_from_text(text, form_fields=None):
    """Accept one unambiguous value per label, including repeated matching headers."""
    found = {'student_id': {}, 'reference_number': {}}

    def add(kind, raw):
        value = _identifier(raw)
        if value:
            found[kind].setdefault(value.casefold(), value)

    lines = [_clean(line).strip() for line in text.splitlines() if line.strip()]
    for index, line in enumerate(lines):
        labels = list(LABEL.finditer(line))
        for position, label in enumerate(labels):
            kind = 'student_id' if label.group('student') else 'reference_number'
            end = labels[position + 1].start() if position + 1 < len(labels) else len(line)
            value = line[label.end() : end].strip().lstrip(':=#').strip()
            if not value and index + 1 < len(lines) and not LABEL.search(lines[index + 1]):
                value = lines[index + 1]
            add(kind, value)
    for name, value in (form_fields or {}).items():
        # Widget names commonly use StudentID / reference_number or a field namespace.
        name = _clean(str(name)).split('.')[-1].replace('_', ' ')
        label = LABEL.fullmatch(name)
        if label and value:
            add('student_id' if label.group('student') else 'reference_number', value)
    ambiguous = [kind for kind, values in found.items() if len(values) > 1]
    if ambiguous:
        raise CertificateFieldsError(
            'PDF contains conflicting student IDs or reference numbers. Upload one certificate with one clear identity.'
        )
    missing = [kind for kind, values in found.items() if not values]
    if missing:
        names = ', '.join(
            'Student ID' if kind == 'student_id' else 'Reference Number' for kind in missing
        )
        raise CertificateFieldsError(
            'PDF could not read '
            + names
            + '. Use a searchable PDF with clearly labeled Student ID and Reference Number fields.'
        )
    return {kind: next(iter(values.values())) for kind, values in found.items()}


def extract_certificate_fields(data):
    document = reader(data)
    parts = []
    count = 0
    try:
        for page in document.pages:
            text = page.extract_text() or ''
            count += len(text)
            if count > 2_000_000:
                raise CertificateFieldsError('PDF text exceeds the supported extraction limit.')
            parts.append(text)
        forms = document.get_form_text_fields() or {}
    except CertificateFieldsError:
        raise
    except Exception:
        raise CertificateFieldsError(
            'PDF identity fields could not be read. Upload a readable certificate PDF.'
        ) from None
    return extract_from_text('\n'.join(parts), forms)
