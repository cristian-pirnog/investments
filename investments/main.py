#!/usr/bin/env python3
"""
Market Watcher CLI

A command-line interface for managing market data with the following commands:
- init: Initialize the database with historical data
- update: Update the database with latest market data
- analyse: Analyze market data with sub-commands (performance, covmat, corr)
- plot: Plot price history for a product
"""

import click

# Import core classes from command modules
from init_db import DatabaseInitializer
from update import MarketUpdater
from analyse_performance import MarketAnalyzer
from analyse_covmat import MarketStatistics
from plot_prices import plot_prices_cmd
from generate_report import ReportGenerator

# Import CLI utilities
from common.cli_utils import db_path_option, common_db_options, period_option
from common.error_handling import CLIContextManager
from common.logging_utils import Logger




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
@click.option('-v', '--verbose', is_flag=True, help='Print detailed information during operations')
@period_option(default='5y', help_text='Period of historical data to fetch (e.g., 1y, 2y, 5y). Default: 5y')
def init(db_path, products_file, verbose, period):
    """Initialize the market data database with historical data."""
    setup_logging(verbose)
    
    # Convert period (days) to years for the initializer
    # Round up to ensure at least 1 year for sub-year periods
    days, description = period
    years = max(1, (days + 364) // 365) if days else 5
    
    with CLIContextManager(DatabaseInitializer, db_path, products_file) as initializer:
        initializer.initialize_database(years=years, verbose=verbose)


@cli.command()
@common_db_options()
@click.option('-v', '--verbose', is_flag=True, help='Print detailed information during operations')
def update(db_path, products_file, verbose):
    """Update the database with the latest market data."""
    setup_logging(verbose)
    with CLIContextManager(MarketUpdater, db_path, products_file) as updater:
        updater.update_market_data()


@cli.command()
@common_db_options()
def cleanup(db_path, products_file):
    """Remove products from database that are not in products.txt."""
    from cleanup import DatabaseCleanup
    with CLIContextManager(DatabaseCleanup, db_path, products_file) as cleaner:
        cleaner.cleanup_database()


@analyse.command()
@db_path_option()
@period_option()
def performance(db_path, period):
    """Calculate performance analysis including drawdown and recovery for each product."""
    # Period is already parsed by the callback in period_option
    days, description = period
    
    with CLIContextManager(MarketAnalyzer, db_path) as analyzer:
        analyzer.analyze_market_data(days=days, period_desc=description)


@analyse.command()
@db_path_option()
@click.option('--days', default=252, help='Number of days to analyze (default: 252 trading days = 1 year)')
def covmat(db_path, days):
    """Calculate and plot covariance matrix of returns."""
    with CLIContextManager(MarketStatistics, db_path) as analyzer:
        analyzer.analyze_statistics(days, include_covariance=True, include_correlation=False)


@analyse.command()
@db_path_option()
@click.option('--days', default=252, help='Number of days to analyze (default: 252 trading days = 1 year)')
def corr(db_path, days):
    """Calculate and plot correlation matrix of returns."""
    with CLIContextManager(MarketStatistics, db_path) as analyzer:
        analyzer.analyze_statistics(days, include_covariance=False, include_correlation=True)


@cli.command()
@db_path_option()
@period_option()
@click.argument('product', required=False)
def plot(db_path, period, product):
    """Plot price history for a product.
    
    PRODUCT: Optional product symbol (e.g., AAPL, TSLA).
             If not provided, you'll be prompted to select from available products.
    """
    # Period is already parsed by the callback in period_option
    period_days, period_desc = period
    
    plot_prices_cmd(product, db_path, period_days, period_desc)


@cli.command()
@db_path_option()
@click.option('--min-drawdown', type=float, default=None, 
              help='Minimum drawdown percentage to include products (e.g., 10 for 10%)')
@click.option('--min-recovery', type=float, default=None,
              help='Minimum recovery percentage to include products (e.g., 20 for 20%)')
@period_option()
@click.option('-o', '--output', default='outputs/report.html',
              help='Output HTML file path (default: outputs/report.html)')
@click.option('-v', '--verbose', is_flag=True, help='Print detailed information during generation')
def report(db_path, min_drawdown, min_recovery, period, output, verbose):
    """Generate an HTML report with performance analysis and price plots.
    
    Filters products based on drawdown and recovery thresholds, then generates
    an HTML report with a performance table and individual price plots.
    
    Examples:
        market-watcher report --min-drawdown 10
        market-watcher report --min-recovery 20 --period 1y
        market-watcher report --min-drawdown 15 --min-recovery 25 -o my_report.html
    """
    setup_logging(verbose)
    
    # If no criteria specified, use defaults
    if min_drawdown is None and min_recovery is None:
        min_drawdown = 5.0  # Default: include products with at least 5% drawdown
    
    # Period is already parsed by the callback in period_option
    period_days, period_desc = period
    
    with CLIContextManager(ReportGenerator, db_path) as generator:
        generator.generate_html_report(
            output_file=output,
            min_drawdown=min_drawdown,
            min_recovery=min_recovery,
            period_days=period_days,
            period_desc=period_desc
        )


if __name__ == "__main__":
    cli()
