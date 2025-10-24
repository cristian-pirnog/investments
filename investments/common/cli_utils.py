#!/usr/bin/env python3
"""
CLI Utilities

Common Click decorators and options for CLI commands.
"""

import click
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass


def _curr_dir() -> Path:
    """Get the current directory of the investments package."""
    return Path(__file__).parent.parent


# Common default paths
DEFAULT_DB_PATH = f'{_curr_dir()}/resources/market_data.db'
DEFAULT_PRODUCTS_FILE = f'{_curr_dir()}/resources/products.txt'


@dataclass
class Period:
    """Represents a time period with days and description."""
    days: Optional[int] = None
    description: Optional[str] = "Maximum period"


def parse_period(ctx, param, value) -> Optional[Period]:
    """Parse a period string like '1y', '6m', '90d' into a Period object.
    
    This is a Click callback function that automatically parses the period option.
    
    Args:
        ctx: Click context (unused)
        param: Click parameter (unused)
        value: Period string with format: <number><suffix>
               Suffixes: y (years), m (months), d (days)
    
    Returns:
        Period object with days and description fields.
        Returns None if no value provided.
        
    Raises:
        click.BadParameter: If the period string format is invalid
    """
    if not value:
        return None
    
    # Parse the period string
    match = re.match(r'^(\d+)([ymd])$', value.lower())
    if not match:
        raise click.BadParameter(
            f"Invalid period format: '{value}'. Use format like '1y', '6m', or '90d'"
        )
    
    num, suffix = match.groups()
    num = int(num)
    
    # Convert to days and create description
    if suffix == 'y':
        days = num * 365
        description = f'{num} year{"s" if num > 1 else ""}'
    elif suffix == 'm':
        days = num * 30  # Approximate month as 30 days
        description = f'{num} month{"s" if num > 1 else ""}'
    else:  # suffix == 'd'
        days = num
        description = f'{num} day{"s" if num > 1 else ""}'
    
    return Period(days=days, description=description)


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


def verbose_option():
    """Decorator for adding -v/--verbose flag option to commands.
    
    Args:
        help_text: Help text for the option
    """
    return click.option('-v', '--verbose', is_flag=True, help='Print detailed information during operations')


def common_db_options():
    """Decorator that adds both db-path and products-file options."""
    def decorator(func):
        func = products_file_option()(func)
        func = db_path_option()(func)
        return func
    return decorator
