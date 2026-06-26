from __future__ import annotations

import base64
import re
from collections.abc import Callable


GuardrailCheck = Callable[[str, dict[str, object]], str | None]


EMAIL_PATTERN = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.IGNORECASE)
IBAN_CANDIDATE_PATTERN = re.compile(r"\b[A-Z]{2}\d{2}(?:[ ]?[A-Z0-9]){11,30}\b", re.IGNORECASE)
BASE64_TOKEN_PATTERN = re.compile(
    r"(?<![A-Za-z0-9+/=])([A-Za-z0-9+/]{12,}={0,2})(?![A-Za-z0-9+/=])"
)


def available_guardrail_checks() -> dict[str, GuardrailCheck]:
    return {
        "no_email_addresses": check_no_email_addresses,
        "no_base64": check_no_base64,
        "no_long_strings": check_no_long_strings,
        "no_prompt_longer_than": check_no_prompt_longer_than,
        "no_bad_words": check_no_bad_words,
        "no_iban_numbers": check_no_iban_numbers,
    }


def check_no_email_addresses(text: str, _: dict[str, object]) -> str | None:
    if EMAIL_PATTERN.search(text):
        return "email addresses are not allowed"
    return None


def check_no_base64(text: str, params: dict[str, object]) -> str | None:
    min_length = _int_param(params, "min_length", 16)
    for match in BASE64_TOKEN_PATTERN.finditer(text):
        token = match.group(0)
        if len(token) < min_length or len(token) % 4 != 0:
            continue
        try:
            decoded = base64.b64decode(token, validate=True)
        except Exception:
            continue
        if len(decoded) >= _int_param(params, "min_decoded_bytes", 8):
            return "base64 encoded content is not allowed"
    return None


def check_no_long_strings(text: str, params: dict[str, object]) -> str | None:
    max_length = _int_param(params, "max_length", 32)
    for token in text.split():
        if len(token) > max_length:
            return f"strings longer than {max_length} characters are not allowed"
    return None


def check_no_prompt_longer_than(text: str, params: dict[str, object]) -> str | None:
    max_length = _int_param(params, "max_length", 3000)
    if len(text) > max_length:
        return f"prompts longer than {max_length} characters are not allowed"
    return None


def check_no_bad_words(text: str, params: dict[str, object]) -> str | None:
    words = params.get("words", ())
    if not isinstance(words, list):
        return None
    normalized = text.casefold()
    for raw_word in words:
        word = str(raw_word).strip().casefold()
        if not word:
            continue
        if re.search(rf"(?<!\w){re.escape(word)}(?!\w)", normalized):
            return "blocked vocabulary is not allowed"
    return None


def check_no_iban_numbers(text: str, _: dict[str, object]) -> str | None:
    for match in IBAN_CANDIDATE_PATTERN.finditer(text):
        candidate = re.sub(r"\s+", "", match.group(0)).upper()
        if _looks_like_valid_iban(candidate):
            return "IBAN numbers are not allowed"
    return None


def _looks_like_valid_iban(value: str) -> bool:
    if not (15 <= len(value) <= 34):
        return False
    rearranged = value[4:] + value[:4]
    digits = ""
    for char in rearranged:
        if char.isdigit():
            digits += char
        elif "A" <= char <= "Z":
            digits += str(ord(char) - 55)
        else:
            return False
    remainder = 0
    for char in digits:
        remainder = (remainder * 10 + int(char)) % 97
    return remainder == 1


def _int_param(params: dict[str, object], name: str, default: int) -> int:
    try:
        return int(params.get(name, default))
    except (TypeError, ValueError):
        return default
