"""Read and validate the product and currency mapping."""

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List

from .logging_utils import get_logger

logger = get_logger()


@dataclass(frozen=True)
class Product:
    ibkr: str
    yahoo_id: str
    currency: str


def read_products_from_file(products_file: str) -> List[Product]:
    """Read IBKR, Yahoo_ID, Currency rows from a UTF-8 CSV file."""
    products = []
    seen_yahoo_ids = set()
    if not Path(products_file).is_file():
        raise FileNotFoundError(f"Products file not found: {products_file}")
    with open(products_file, newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        required = {"IBKR", "Yahoo_ID", "Currency"}
        if not reader.fieldnames or not required.issubset(reader.fieldnames):
            raise ValueError(
                f"Products CSV must contain columns: {', '.join(sorted(required))}"
            )
        for line_number, row in enumerate(reader, 2):
            if None in row:
                raise ValueError(f"Unexpected extra column on line {line_number}")
            ibkr = (row["IBKR"] or "").strip()
            yahoo_id = (row["Yahoo_ID"] or "").strip()
            currency = (row["Currency"] or "").strip().upper()
            if not ibkr or not yahoo_id or len(currency) != 3 or not currency.isalpha():
                raise ValueError(f"Invalid product on line {line_number}")
            if yahoo_id in seen_yahoo_ids:
                raise ValueError(f"Duplicate Yahoo_ID {yahoo_id} on line {line_number}")
            seen_yahoo_ids.add(yahoo_id)
            products.append(Product(ibkr, yahoo_id, currency))
    logger.debug(f"Read {len(products)} products from {products_file}")
    return products
