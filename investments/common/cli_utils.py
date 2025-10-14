#!/usr/bin/env python3
"""
CLI Utilities

Common Click decorators and options for CLI commands.
"""

import click
from pathlib import Path


def _curr_dir() -> Path:
    """Get the current directory of the investments package."""
    return Path(__file__).parent.parent


# Common default paths
DEFAULT_DB_PATH = f'{_curr_dir()}/resources/market_data.db'
DEFAULT_PRODUCTS_FILE = f'{_curr_dir()}/resources/products.txt'


def db_path_option(help_text: str = 'Path to the SQLite database file'):
    """Decorator for adding --db-path option to commands."""
    return click.option('--db-path', default=DEFAULT_DB_PATH, help=help_text)


def products_file_option(help_text: str = 'Path to the products file'):
    """Decorator for adding --products-file option to commands."""
    return click.option('--products-file', default=DEFAULT_PRODUCTS_FILE, help=help_text)


def common_db_options():
    """Decorator that adds both db-path and products-file options."""
    def decorator(func):
        func = products_file_option()(func)
        func = db_path_option()(func)
        return func
    return decorator
