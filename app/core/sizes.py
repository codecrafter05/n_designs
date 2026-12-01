"""Fixed made-to-order sizes. Admins set a price per color; customers pick from these lists."""

from __future__ import annotations

STANDARD_SIZE = "standard"
LENGTHS = ["48", "50", "52", "54", "56", "58", "60", "62", "64"]
CHESTS = ["S", "M", "L", "XL", "XXL", "XXXL", "XXXXL", "XXXXXL"]


def length_label(value: str | None) -> str:
    text = (value or "").strip()
    if text.endswith('"'):
        text = text[:-1].strip()
    return f'{text}"' if text else ""


def is_fixed_length(value: str | None) -> bool:
    text = (value or "").strip()
    if text.endswith('"'):
        text = text[:-1].strip()
    return text in LENGTHS


def is_fixed_chest(value: str | None) -> bool:
    return (value or "").strip() in CHESTS


def offer_variant(color):
    """The color's sellable row. Fixed sizes share this price and quantity."""
    variants = list(getattr(color, "variants", None) or [])
    for variant in variants:
        if variant.size == STANDARD_SIZE:
            return variant
    return variants[0] if variants else None


def sellable_variants(product) -> list:
    standards = [
        variant
        for color in product.colors
        for variant in color.variants
        if variant.size == STANDARD_SIZE
    ]
    if standards:
        return standards
    return [variant for color in product.colors for variant in color.variants]


def tracks_stock(stock_quantity) -> bool:
    return stock_quantity is not None
