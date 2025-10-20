#!/usr/bin/env python3
"""
File Utilities

Common functions for file operations across the application.
"""

import os
from typing import List

from .logging_utils import get_logger

logger = get_logger()


def read_products_from_file(products_file: str) -> List[str]:
    """
    Read product symbols from a text file.
    
    Args:
        products_file: Path to the file containing product symbols (one per line)
        
    Returns:
        List of product symbols, empty list if file not found or error occurs
        
    Raises:
        FileNotFoundError: If the products file doesn't exist
        IOError: If there's an error reading the file
    """
    if not os.path.exists(products_file):
        raise FileNotFoundError(f"Products file not found: {products_file}")
    
    try:
        with open(products_file, 'r') as f:
            products = [line.strip() for line in f if line.strip()]
        logger.debug(f"Read {len(products)} products from {products_file}")
        return products
    except IOError as e:
        raise IOError(f"Error reading products file:\n\t\t{e}")
