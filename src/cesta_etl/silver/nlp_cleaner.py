"""Utilitários de NLP e padronização de unidades para a Camada Silver."""

from __future__ import annotations

import re
import unicodedata

PT_STOPWORDS: frozenset[str] = frozenset(
    {
        "a",
        "ao",
        "aos",
        "as",
        "c",
        "com",
        "da",
        "das",
        "de",
        "do",
        "dos",
        "e",
        "em",
        "na",
        "nas",
        "no",
        "nos",
        "o",
        "os",
        "ou",
        "p",
        "para",
        "por",
        "s",
        "sem",
        "tipo",
        "tp",
        "trad",
        "tradicional",
        "un",
        "und",
        "unid",
    }
)

_PACK_UNIT_PREFIXES: tuple[str, ...] = ("CX", "FD", "FDO", "FARDO", "CAIXA")
_KG_UNIT_PREFIXES: tuple[str, ...] = ("KG", "KILO", "QUILO")
_LITER_UNIT_PREFIXES: tuple[str, ...] = ("L", "LT", "LITRO")
_UNIT_PREFIXES: tuple[str, ...] = ("UN", "PC", "PCT", "PTE", "LA", "SH", "SACHE", "BD", "EMB")

_QTY_PATTERN = re.compile(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*(kg|g|gr|ml|l|lt)\b")


def normalize_text(text: str | None) -> str:
    """Remove acentos, converte para minúsculas e normaliza espaços/pontuação."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", str(text))
    ascii_text = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-zA-Z0-9.,]+", " ", ascii_text.lower())
    return re.sub(r"\s+", " ", cleaned).strip()


def tokenize_without_stopwords(text: str | None) -> list[str]:
    """Tokeniza a descrição removendo conectores/stopwords e tokens puramente numéricos."""
    normalized = normalize_text(text)
    if not normalized:
        return []
    tokens = re.split(r"[\s.,]+", normalized)
    return [tok for tok in tokens if tok and tok not in PT_STOPWORDS and not tok.isdigit()]


def normalize_unit(raw_unit: str | None) -> str:
    """Classifica unidade da SEFAZ em 'KG', 'L', 'UN', 'PACK' (descartável) ou 'OTHER'."""
    if not raw_unit:
        return "OTHER"
    upper = re.sub(r"[^A-Z]", "", str(raw_unit).upper())
    if not upper:
        return "OTHER"
    if upper.startswith(_PACK_UNIT_PREFIXES):
        return "PACK"
    if upper.startswith(_KG_UNIT_PREFIXES):
        return "KG"
    if upper.startswith(_LITER_UNIT_PREFIXES):
        return "L"
    if upper.startswith(_UNIT_PREFIXES):
        return "UN"
    return "OTHER"


def extract_pack_quantity(description: str | None, default_qty: float, target_unit: str) -> float:
    """Extrai peso (em kg) ou volume (em L) da descrição; cai para default_qty quando ausente."""
    normalized = normalize_text(description)
    if not normalized:
        return default_qty

    matches = _QTY_PATTERN.findall(normalized)
    if not matches:
        return default_qty

    raw_val, raw_uom = matches[-1]
    value = float(raw_val.replace(",", "."))
    if value <= 0:
        return default_qty

    if target_unit == "KG":
        if raw_uom == "kg":
            return value
        if raw_uom in {"g", "gr"}:
            return value / 1000.0
    elif target_unit == "L":
        if raw_uom in {"l", "lt"}:
            return value
        if raw_uom == "ml":
            return value / 1000.0

    return default_qty
