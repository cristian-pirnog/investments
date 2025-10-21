#!/usr/bin/env python3
"""
CLI Utilities

Common Click decorators and options for CLI commands.
"""

import click
import re
from pathlib import Path
from typing import Tuple, Optional


def _curr_dir() -> Path:
    """Get the current directory of the investments package."""
    return Path(__file__).parent.parent


# Common default paths
DEFAULT_DB_PATH = f'{_curr_dir()}/resources/market_data.db'
DEFAULT_PRODUCTS_FILE = f'{_curr_dir()}/resources/products.txt'


def parse_period(ctx, param, value) -> Tuple[Optional[int], Optional[str]]:
    """Parse a period string like '1y', '6m', '90d' into days and description.
    
    This is a Click callback function that automatically parses the period option.
    
    Args:
        ctx: Click context (unused)
        param: Click parameter (unused)
        value: Period string with format: <number><suffix>
               Suffixes: y (years), m (months), d (days)
    
    Returns:
        Tuple of (days, description) where description is a human-readable string.
        Returns (None, None) if no value provided.
        
    Raises:
        click.BadParameter: If the period string format is invalid
    """
    if not value:
        return (None, None)
    
    # Parse the period string
    match = re.match(r'^(\d+)([ymd])$', value.lower())
    if not match:
        raise click.BadParameter(
            f"Invalid period format: '{value}'. Use format like '1y', '6m', or '90d'"
        )
    
    num, suffix = match.groups()
    num = int(num)
    
    if suffix == 'y':
        days = num * 365
        description = f"last {num} year{'s' if num > 1 else ''}"
    elif suffix == 'm':
        days = num * 30  # Approximate month as 30 days
        description = f"last {num} month{'s' if num > 1 else ''}"
    elif suffix == 'd':
        days = num
        description = f"last {num} day{'s' if num > 1 else ''}"
    
    return (days, description)


def db_path_option(help_text: str = 'Path to the SQLite database file'):
    """Decorator for adding --db-path option to commands."""
    return click.option('--db-path', default=DEFAULT_DB_PATH, help=help_text)


def products_file_option(help_text: str = 'Path to the products file'):
    """Decorator for adding --products-file option to commands."""
    return click.option('--products-file', default=DEFAULT_PRODUCTS_FILE, help=help_text)


def period_option(default: str = None, help_text: str = 'Limit to period (e.g., 1y, 6m, 90d). Default: all historical data'):
    """Decorator for adding --period option to commands with automatic parsing.
    
    Args:
        default: Default period string (e.g., '5y'). If None, no default is used.
        help_text: Help text for the option
    """
    return click.option(
        '-p',
        '--period',
        default=default,
        type=str,
        callback=parse_period,
        help=help_text
    )


def common_db_options():
    """Decorator that adds both db-path and products-file options."""
    def decorator(func):
        func = products_file_option()(func)
        func = db_path_option()(func)
        return func
    return decorator
