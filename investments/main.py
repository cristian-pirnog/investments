#!/usr/bin/env python3
"""
Market Watcher CLI

A command-line interface for managing market data with the following commands:
- init: Initialize the database with historical data
- update: Update the database with latest market data
- analyse: Analyze market data with sub-commands (drawdown, covmat, corr)
"""

import click
from pathlib import Path

# Import core classes from command modules
from init_db import DatabaseInitializer
from update import MarketUpdater
from analyse_drawdown import MarketAnalyzer
from analyse_covmat import MarketStatistics


def _curr_dir() -> Path:
    return Path(__file__).parent

market_data_db = f'{_curr_dir()}/resources/market_data.db'
products_file = f'{_curr_dir()}/resources/products.txt'


@click.group()
def cli():
    """Market Watcher - A tool for managing and analyzing market data."""
    pass


@cli.group()
def analyse():
    """Analyze market data with various methods."""
    pass


@cli.command()
@click.option('--db-path', default=market_data_db, help='Path to the SQLite database file')
@click.option('--products-file', default=products_file, help='Path to the products file')
@click.argument('years', type=int)
def init(db_path, products_file, years):
    """Initialize the market data database with historical data.
    
    YEARS: Number of years of historical data to fetch (e.g., 1, 2, 5)
    """
    initializer = DatabaseInitializer(db_path, products_file)
    try:
        initializer.initialize_database(years=years)
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"❌ An error occurred: {e}")
    finally:
        initializer.close()


@cli.command()
@click.option('--db-path', default=market_data_db, help='Path to the SQLite database file')
@click.option('--products-file', default=products_file, help='Path to the products file')
def update(db_path, products_file):
    """Update the database with the latest market data."""
    updater = MarketUpdater(db_path, products_file)
    try:
        updater.update_market_data()
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"❌ An error occurred: {e}")
    finally:
        updater.close()


@analyse.command()
@click.option('--db-path', default=market_data_db, help='Path to the SQLite database file')
def drawdown(db_path):
    """Calculate drawdown analysis for each product."""
    analyzer = MarketAnalyzer(db_path)
    try:
        analyzer.analyze_market_data()
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"❌ An error occurred: {e}")
    finally:
        analyzer.close()


@analyse.command()
@click.option('--db-path', default=market_data_db, help='Path to the SQLite database file')
@click.option('--days', default=252, help='Number of days to analyze (default: 252 trading days = 1 year)')
def covmat(db_path, days):
    """Calculate and plot covariance matrix of returns."""
    analyzer = MarketStatistics(db_path)
    try:
        analyzer.analyze_statistics(days, include_covariance=True, include_correlation=False)
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"❌ An error occurred: {e}")
    finally:
        analyzer.close()


@analyse.command()
@click.option('--db-path', default=market_data_db, help='Path to the SQLite database file')
@click.option('--days', default=252, help='Number of days to analyze (default: 252 trading days = 1 year)')
def corr(db_path, days):
    """Calculate and plot correlation matrix of returns."""
    analyzer = MarketStatistics(db_path)
    try:
        analyzer.analyze_statistics(days, include_covariance=False, include_correlation=True)
    except KeyboardInterrupt:
        print("\n⚠️  Process interrupted by user")
    except Exception as e:
        print(f"❌ An error occurred: {e}")
    finally:
        analyzer.close()


if __name__ == "__main__":
    cli()
