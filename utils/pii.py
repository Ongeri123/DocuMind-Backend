import re

# PII patterns to detect and mask
PII_PATTERNS = [
    # Email addresses
    (r'[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}', '[EMAIL]'),

    # Phone numbers — must start with +, 07, 01, or area code pattern
    (r'(\+\d{1,3}[\s\-]?\d{6,12}|\b0[17]\d{8}\b|\(\d{3}\)[\s\-]?\d{3}[\s\-]?\d{4})', '[PHONE]'),

    # Kenyan National ID — 8 digit number
    (r'\b\d{8}\b', '[ID_NUMBER]'),

    # Passport numbers — 2 letters followed by 7 digits
    (r'\b[A-Z]{2}\d{7}\b', '[PASSPORT]'),

    # Credit card numbers
    (r'\b\d{4}[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b', '[CREDIT_CARD]'),
]

def mask_pii(text: str) -> str:
    """
    Scan text for PII patterns and replace with placeholders.
    Returns the masked text safe to send to the AI.
    """
    masked = text
    for pattern, placeholder in PII_PATTERNS:
        masked = re.sub(pattern, placeholder, masked)
    return masked

def detect_pii(text: str) -> dict:
    """
    Scan text and return what types of PII were found.
    Used to warn the user before processing.
    """
    found = {}
    labels = ['email', 'phone', 'id_number', 'passport', 'credit_card']

    for (pattern, _), label in zip(PII_PATTERNS, labels):
        matches = re.findall(pattern, text)
        if matches:
            found[label] = len(matches)

    return found