#!/usr/bin/env python3
"""
Database Info Command Module

Displays summary information about products in the database including date ranges,
data coverage, latest prices, and volatility statistics.
"""

from tabulate import tabulate
import numpy as np
import polars as pl
from datetime import datetime, timedelta, date

from common.base_analyzer import BaseMarketAnalyzer
from common.logging_utils import get_logger
from common.constants import TABULATE_FORMAT, TRADING_DAYS_PER_YEAR, CHECK_MARK_COLOR, CROSS_MARK_COLOR

logger = get_logger()


def get_previous_workday() -> date:
    """Calculate the previous work day (Monday-Friday).
    
    Returns:
        The date of the previous work day
    """
    today = datetime.now().date()
    previous_day = today - timedelta(days=1)
    
    # If previous day is Sunday (6), go back to Friday (2 days)
    if previous_day.weekday() == 6:
        previous_day -= timedelta(days=2)
    # If previous day is Saturday (5), go back to Friday (1 day)
    elif previous_day.weekday() == 5:
        previous_day -= timedelta(days=1)
    
    return previous_day


class DatabaseInfo(BaseMarketAnalyzer):
    """Handles database information display."""
    
    def calculate_product_info(self) -> pl.DataFrame:
        """Calculate comprehensive information for all products in the database.
        
        Returns:
            Polars DataFrame with columns: productId, first_date, last_date, 
            total_days, last_price, volatility_1y_percent, volatility_all_percent
        """
        self.ensure_connection()
        
        # Fetch all data at once using Polars
        df = self.market_data.get_all_products_data_polars(
            volatility_days=None,
            period_days=None
        )
        
        if df.is_empty():
            logger.warning("No data found in database")
            return pl.DataFrame()
        
        # Calculate basic stats for each product
        df_sorted = df.select(['productId', 'date', 'close']).sort(['productId', 'date'])
        
        # Get date ranges and last price
        basic_stats = df_sorted.group_by('productId').agg([
            pl.col('date').min().alias('first_date'),
            pl.col('date').max().alias('last_date'),
            pl.col('date').n_unique().alias('total_days'),
            pl.col('close').last().alias('last_price')
        ])
        
        # Calculate volatility over entire period
        df_with_returns = df_sorted.with_columns([
            (pl.col('close').log().diff()).over('productId').alias('returns')
        ])
        
        volatility_all = df_with_returns.group_by('productId').agg([
            (pl.col('returns').std() * np.sqrt(TRADING_DAYS_PER_YEAR) * 100).alias('volatility_all_percent')
        ])
        
        # Calculate volatility over last year (TRADING_DAYS_PER_YEAR trading days)
        max_date = df_sorted.select(pl.col('date').max()).item()
        min_date_1y = max_date - timedelta(days=365)
        
        df_1y = df_sorted.filter(pl.col('date') >= min_date_1y)
        df_1y_with_returns = df_1y.with_columns([
            (pl.col('close').log().diff()).over('productId').alias('returns')
        ])
        
        volatility_1y = df_1y_with_returns.group_by('productId').agg([
            (pl.col('returns').std() * np.sqrt(TRADING_DAYS_PER_YEAR) * 100).alias('volatility_1y_percent')
        ])
        
        # Join all stats together
        result_df = basic_stats.join(
            volatility_1y, on='productId', how='left'
        ).join(
            volatility_all, on='productId', how='left'
        ).sort('productId')
        
        return result_df
    
    def display_database_info(self):
        """Display database information in a formatted table."""
        logger.info("Analyzing database...")
        
        info_df = self.calculate_product_info()
        
        if info_df.is_empty():
            logger.warning("No products found in database")
            return
        
        # Get the expected previous work day
        expected_date = get_previous_workday()
        
        GREEN = '\033[92m'
        RESET = '\033[0m'
        # Convert to list of dictionaries for tabulate
        rows = []
        for row in info_df.iter_rows(named=True):
            # Check if data is up-to-date
            is_updated = row['last_date'] == expected_date
            status_indicator = CHECK_MARK_COLOR if is_updated else CROSS_MARK_COLOR
            
            rows.append([
                row['productId'],
                status_indicator,
                row['first_date'].strftime('%Y-%m-%d'),
                row['last_date'].strftime('%Y-%m-%d'),
                row['total_days'],
                f"{row['last_price']:.2f}",
                f"{row['volatility_1y_percent']:.2f}%" if row['volatility_1y_percent'] is not None else "N/A",
                f"{row['volatility_all_percent']:.2f}%" if row['volatility_all_percent'] is not None else "N/A"
            ])
        
        headers = [
            'Product',
            'Current',
            'First Date',
            'Last Date',
            'Total Days',
            'Last Price',
            'Volatility (1Y)',
            'Volatility (All)'
        ]
        
        print(tabulate(rows, headers=headers, tablefmt=TABULATE_FORMAT))
        print(f"\nTotal products: {len(rows)}")
        print(f"Expected last date (previous work day): {expected_date.strftime('%Y-%m-%d')}")
        print()
    
    def analyze(self):
        """Implementation of abstract analyze method."""
        self.display_database_info()
