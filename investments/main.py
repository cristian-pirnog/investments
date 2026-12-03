#!/usr/bin/env python3
"""
Market Watcher CLI

A command-line interface for managing market data with the following commands:
- init: Initialize the database with historical data
- update: Update the database with latest market data
- info: Display information about products in the database
- analyse: Analyze market data with sub-commands (performance, covmat, corr)
- plot: Plot price history for a product
- report: Generate HTML reports with performance analysis
"""

import click

# Import core classes from command modules
from init_db import DatabaseInitializer
from market_data import MarketData
from update import MarketUpdater
from analyse_performance import MarketAnalyzer
from analyse_covmat import MarketStatistics
from plot_prices import plot_prices_cmd
from generate_report import ReportGenerator
from db_info import DatabaseInfo

# Import CLI utilities
from common.cli_utils import (
    db_path_option,
    common_db_options,
    period_option,
    verbose_option,
)
from common.error_handling import CLIContextManager
from common.logging_utils import Logger
from common.constants import DAYS_PER_YEAR


def setup_logging(verbose: bool = False):
    """Configure logging based on verbosity level.

    Args:
        verbose: If True, set logging level to DEBUG, otherwise INFO
    """
    logger = Logger()
    logger.configure(verbose=verbose)


@click.group()
def cli():
    """Market Watcher - A tool for managing and analyzing market data."""
    pass


@cli.group()
def analyse():
    """Analyze market data with various methods."""
    pass


@cli.command()
@common_db_options()
@verbose_option()
@period_option(
    default="5y",
    help_text="Period of historical data to fetch (e.g., 1y, 2y, 5y). Default: 5y",
)
def init(db_path, products_file, verbose, period):
    """Initialize the market data database with historical data."""
    setup_logging(verbose)

    # Convert period (days) to years for the initializer
    # Round up to ensure at least 1 year for sub-year periods
    years = max(1, (period.days + 364) // 365) if period and period.days else 5

    with CLIContextManager(MarketData, db_path) as market_data:
        initializer = DatabaseInitializer(market_data, products_file)
        try:
            initializer.initialize_database(years=years, verbose=verbose)
        finally:
            initializer.close()


@cli.command()
@common_db_options()
@verbose_option()
def update(db_path, products_file, verbose):
    """Update the database with the latest market data."""
    setup_logging(verbose)
    with CLIContextManager(MarketData, db_path) as market_data:
        updater = MarketUpdater(market_data, products_file)
        try:
            updater.update_market_data()
        finally:
            updater.close()


@cli.command()
@common_db_options()
def cleanup(db_path, products_file):
    """Remove products from database that are not in products.csv."""
    from cleanup import DatabaseCleanup

    with CLIContextManager(MarketData, db_path) as market_data:
        DatabaseCleanup(market_data, products_file).cleanup_database()


@cli.command()
@db_path_option()
@click.option(
    "--check",
    is_flag=True,
    help="Only show products missing data for the previous work day",
)
def info(db_path, check):
    """Display information about products in the database.

    Shows for each product:
    - First and last date of data
    - Total number of trading days
    - Latest closing price
    - Annualized volatility over the last year
    - Annualized volatility over the entire period

    Use --check to see only products that need updating.
    """
    with CLIContextManager(MarketData, db_path) as market_data:
        DatabaseInfo(market_data).display_database_info(check_only=check)


@analyse.command()
@db_path_option()
@period_option()
def performance(db_path, period):
    """Calculate performance analysis including drawdown and recovery for each product."""
    with CLIContextManager(MarketData, db_path) as market_data:
        MarketAnalyzer(market_data).analyze_market_data(period=period)


@analyse.command()
@db_path_option()
@click.option(
    "--days",
    default=DAYS_PER_YEAR,
    help=f"Number of days to analyze (default: {DAYS_PER_YEAR} trading days = 1 year)",
)
def covmat(db_path, days):
    """Calculate and plot covariance matrix of returns."""
    with CLIContextManager(MarketData, db_path) as market_data:
        MarketStatistics(market_data).analyze_statistics(
            days, include_covariance=True, include_correlation=False
        )


@analyse.command()
@db_path_option()
@click.option(
    "--days",
    default=DAYS_PER_YEAR,
    help=f"Number of days to analyze (default: {DAYS_PER_YEAR} trading days = 1 year)",
)
def corr(db_path, days):
    """Calculate and plot correlation matrix of returns."""
    with CLIContextManager(MarketData, db_path) as market_data:
        MarketStatistics(market_data).analyze_statistics(
            days, include_covariance=False, include_correlation=True
        )


@cli.command()
@db_path_option()
@period_option()
@click.argument("product", required=False)
def plot(db_path, period, product):
    """Plot price history for a product.

    PRODUCT: Optional product symbol (e.g., AAPL, TSLA).
             If not provided, you'll be prompted to select from available products.
    """
    with CLIContextManager(MarketData, db_path) as market_data:
        plot_prices_cmd(market_data, product, period)


@cli.command()
@db_path_option()
@period_option()
@verbose_option()
@click.option(
    "--min-drawdown",
    type=click.FloatRange(0.2, 0.9),
    default=0.5,
    help="Minimum volatility-normalized drawdown to include products (default: 0.5)",
)
@click.option(
    "--min-recovery",
    type=click.FloatRange(0.1, 0.5),
    default=0.3,
    help="Minimum volatility-normalized recovery to include products (default: 0.3)",
)
@click.option(
    "-o",
    "--output",
    default="outputs/report.html",
    help="Output HTML file path (default: outputs/report.html)",
)
def report(db_path, min_drawdown, min_recovery, period, output, verbose):
    f"""Generate an HTML report with performance analysis and price plots.
    
    Filters products based on volatility-normalized drawdown and recovery thresholds.
    Volatility is calculated over 1 year ({DAYS_PER_YEAR} trading days). Products with higher
    volatility need larger price movements to be included in the report.
    
    The normalized values are calculated as: (price_change / volatility)
    For example, a 20% drawdown with 40% volatility = 0.5 normalized drawdown
    
    Examples:
        market-watcher report --min-drawdown 0.5
        market-watcher report --min-recovery 0.4 --period 1y
        market-watcher report --min-drawdown 0.6 --min-recovery 0.4 -o my_report.html
    """
    setup_logging(verbose)

    with CLIContextManager(MarketData, db_path) as market_data:
        ReportGenerator(market_data).generate_html_report(
            output_file=output,
            min_drawdown=min_drawdown,
            min_recovery=min_recovery,
            period=period,
        )


if __name__ == "__main__":
    cli()
