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
from typing import Tuple

from common.logging_utils import get_logger
from common.constants import (
    CROSS_MARK_FAT,
    TABULATE_FORMAT,
    TRADING_DAYS_PER_YEAR,
    CHECK_MARK_COLOR,
    CROSS_MARK_COLOR,
)
from market_data import MarketData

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


class DatabaseInfo:
    """Handles database information display."""

    def __init__(self, market_data: MarketData):
        self.market_data = market_data

    def calculate_product_info(self) -> pl.DataFrame:
        """Calculate comprehensive information for all products in the database.

        Returns:
            Polars DataFrame with columns: Product, First Date, Last Date,
            Total Days, Last Price (CHF), Volatility (1Y), Volatility (All)
        """
        # Fetch all data at once using Polars
        df = self.market_data.get_all_products_data_polars(
            volatility_days=None, period_days=None
        )

        if df.is_empty():
            logger.warning("No data found in database")
            return pl.DataFrame()

        # Calculate basic stats for each product
        df_sorted = df.select(["productId", "date", "close"]).sort(
            ["productId", "date"]
        )

        # Get date ranges and last price
        basic_stats = df_sorted.group_by("productId").agg(
            [
                pl.col("date").min().alias("First Date"),
                pl.col("date").max().alias("Last Date"),
                pl.col("date").n_unique().alias("Total Days"),
                pl.col("close").last().alias("Last Price (CHF)"),
            ]
        )

        # Calculate volatility over entire period
        df_with_returns = df_sorted.with_columns(
            [(pl.col("close").log().diff()).over("productId").alias("returns")]
        )

        volatility_all = df_with_returns.group_by("productId").agg(
            [
                (pl.col("returns").std() * np.sqrt(TRADING_DAYS_PER_YEAR) * 100).alias(
                    "Volatility (All)"
                )
            ]
        )

        # Calculate volatility over last year (TRADING_DAYS_PER_YEAR trading days)
        max_date = df_sorted.select(pl.col("date").max()).item()
        min_date_1y = max_date - timedelta(days=365)

        df_1y = df_sorted.filter(pl.col("date") >= min_date_1y)
        df_1y_with_returns = df_1y.with_columns(
            [(pl.col("close").log().diff()).over("productId").alias("returns")]
        )

        volatility_1y = df_1y_with_returns.group_by("productId").agg(
            [
                (pl.col("returns").std() * np.sqrt(TRADING_DAYS_PER_YEAR) * 100).alias(
                    "Volatility (1Y)"
                )
            ]
        )

        # Join all stats together and rename productId to Product
        result_df = (
            basic_stats.join(volatility_1y, on="productId", how="left")
            .join(volatility_all, on="productId", how="left")
            .sort("productId")
            .rename({"productId": "Product"})
        )

        return result_df

    def display_database_info(self, check_only: bool = False):
        """Display database information in a formatted table.

        Args:
            check_only: If True, only show products missing data for the previous work day
        """
        logger.info("Analyzing database...")

        info_df = self.calculate_product_info()

        if info_df.is_empty():
            logger.warning("No products found in database")
            return

        # Get the expected previous work day
        expected_date = get_previous_workday()

        info_df = info_df.with_columns(
            pl.when(pl.col("Last Date") >= expected_date)
            .then(pl.lit(CHECK_MARK_COLOR))
            .otherwise(pl.lit(CROSS_MARK_COLOR))
            .alias("Current")
        )

        if info_df.is_empty():
            print(f"\n{CROSS_MARK_FAT}No products found in database")
            return

        if check_only:
            info_df = info_df.filter(pl.col("Current") == CROSS_MARK_COLOR)

        print(
            f"Expected last date (previous work day): {expected_date.strftime('%Y-%m-%d')}"
        )

        if info_df.is_empty():
            print(f"\n{CHECK_MARK_COLOR} All products are up-to-date!")
            return
        else:
            print(f"\n{CROSS_MARK_COLOR} {len(info_df)} product(s) missing data\n")

        print(
            tabulate(
                info_df.transpose(), tablefmt=TABULATE_FORMAT, headers=(info_df.columns)
            )
        )

    def get_check_results(self) -> Tuple[pl.DataFrame, date]:
        """Get database check results for integration into reports.

        Returns:
            Tuple of (DataFrame with product info, expected_date)
            The DataFrame includes a 'Current' column with check/cross marks
        """
        info_df = self.calculate_product_info()
        expected_date = get_previous_workday()

        if info_df.is_empty():
            return pl.DataFrame(), expected_date

        # Add Current column with check/cross marks
        info_df = info_df.with_columns(
            pl.when(pl.col("Last Date") == expected_date)
            .then(pl.lit(CHECK_MARK_COLOR))
            .otherwise(pl.lit(CROSS_MARK_COLOR))
            .alias("Current")
        )

        return info_df, expected_date

    def analyze(self):
        """Implementation of abstract analyze method."""
        self.display_database_info()
