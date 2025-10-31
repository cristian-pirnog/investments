#!/usr/bin/env python3
"""
Analyse Performance Command Module

Handles performance analysis including drawdown and recovery metrics for market data.
"""

from typing import Optional
from tabulate import tabulate
import numpy as np
import polars as pl
from datetime import timedelta

from common.logging_utils import get_logger
from common.cli_utils import Period
from common.constants import (
    TABULATE_FORMAT,
    DAYS_PER_YEAR,
    TRADING_DAYS_PER_YEAR,
    CHECK_MARK_FAT,
)
from market_data import MarketData

logger = get_logger()


class MarketAnalyzer:
    """Handles market data performance analysis."""

    def __init__(self, market_data: MarketData):
        self.market_data = market_data

    def calculate_drawdowns(self, period: Optional[Period] = None) -> pl.DataFrame:
        """Calculate drawdown and recovery for all products using vectorized Polars operations.

        Args:
            period: Optional Period object to limit the analysis to

        Returns:
            Polars DataFrame with columns: productId, highest_close, latest_close,
            lowest_after_peak, drawdown_amount, drawdown_percent, recovery_amount, recovery_percent
        """
        # Determine period days
        period_days = period.days if period else None

        # Fetch all data at once using Polars (single query!)
        df = self.market_data.get_all_products_data_polars(
            volatility_days=None, period_days=period_days
        )

        if df.is_empty():
            logger.warning("No data found for analysis")
            return pl.DataFrame()

        # Filter to period window if specified
        df_stats = df.select(["productId", "date", "close"]).sort(["productId", "date"])

        if period_days is not None:
            max_date = df_stats.select(pl.col("date").max()).item()
            min_date_period = max_date - timedelta(days=period_days)
            df_stats = df_stats.filter(pl.col("date") >= min_date_period)

        # Calculate statistics for all products vectorized
        stats_agg = df_stats.group_by("productId").agg(
            [
                pl.col("close").max().alias("highest_close"),
                pl.col("close").last().alias("latest_close"),
                pl.col("close").arg_max().alias("peak_idx"),
            ]
        )

        # Find lowest price after peak for each product (vectorized)
        df_with_idx = df_stats.with_columns(
            [pl.col("date").cum_count().over("productId").alias("idx")]
        )

        # Join with peak indices
        df_with_peak = df_with_idx.join(
            stats_agg.select(["productId", "peak_idx"]), on="productId", how="left"
        )

        # Filter to dates after peak and find minimum
        lowest_after_peak = (
            df_with_peak.filter(pl.col("idx") >= pl.col("peak_idx"))
            .group_by("productId")
            .agg([pl.col("close").min().alias("lowest_after_peak")])
        )

        # Combine all statistics
        final_df = stats_agg.join(lowest_after_peak, on="productId", how="left")

        # Calculate drawdown and recovery metrics (vectorized)
        final_df = final_df.with_columns(
            [
                (pl.col("highest_close") - pl.col("latest_close")).alias(
                    "drawdown_amount"
                ),
                (
                    (pl.col("highest_close") - pl.col("latest_close"))
                    / pl.col("highest_close")
                    * 100
                ).alias("drawdown_percent"),
                (pl.col("latest_close") - pl.col("lowest_after_peak")).alias(
                    "recovery_amount"
                ),
                (
                    pl.when(pl.col("lowest_after_peak") > 0)
                    .then(
                        (pl.col("latest_close") - pl.col("lowest_after_peak"))
                        / pl.col("lowest_after_peak")
                        * 100
                    )
                    .otherwise(0)
                ).alias("recovery_percent"),
            ]
        )

        # Drop the peak_idx column as it's not needed in output
        final_df = final_df.drop("peak_idx")

        return final_df

    def calculate_volatilities(
        self, period: Optional[Period] = None, volatility_days: int = DAYS_PER_YEAR
    ) -> pl.DataFrame:
        f"""Calculate annualized volatility for all products using vectorized Polars operations.
        
        Args:
            period: Optional Period object to limit the analysis to (for drawdown/recovery calculation)
            volatility_days: Number of days to use for volatility calculation (default: {DAYS_PER_YEAR} trading days = 1 year)
        
        Returns:
            Polars DataFrame with columns: productId, volatility_percent, volatility_decimal,
            highest_close, latest_close, lowest_after_peak, drawdown_amount, drawdown_percent,
            recovery_amount, recovery_percent
        """
        # Determine period days for statistics
        period_days = period.days if period else None

        # Fetch all data at once using Polars (single query!)
        df = self.market_data.get_all_products_data_polars(
            volatility_days=volatility_days, period_days=period_days
        )

        if df.is_empty():
            logger.warning("No data found for analysis")
            return pl.DataFrame()

        # ===== VOLATILITY CALCULATION (VECTORIZED) =====
        # Calculate returns for all products at once
        df_volatility = df.select(["productId", "date", "close"]).sort(
            ["productId", "date"]
        )

        # Filter to volatility window
        if volatility_days is not None:
            max_date = df_volatility.select(pl.col("date").max()).item()
            min_date_vol = max_date - timedelta(days=volatility_days)
            df_volatility = df_volatility.filter(pl.col("date") >= min_date_vol)

        # Calculate percentage returns for each product
        df_volatility = df_volatility.with_columns(
            [(pl.col("close").pct_change().over("productId")).alias("returns")]
        )

        # Calculate annualized volatility for all products in one operation
        volatility_stats = (
            df_volatility.group_by("productId")
            .agg(
                [
                    (pl.col("returns").std() * np.sqrt(TRADING_DAYS_PER_YEAR)).alias(
                        "volatility_decimal"
                    ),
                    pl.col("returns").count().alias("n_returns"),
                ]
            )
            .filter(
                pl.col("n_returns") >= 2  # Need at least 2 returns
            )
            .with_columns(
                [(pl.col("volatility_decimal") * 100).alias("volatility_percent")]
            )
        )

        # ===== DRAWDOWN/RECOVERY CALCULATION (VECTORIZED) =====
        # Filter to period window for statistics
        df_stats = df.select(["productId", "date", "close"]).sort(["productId", "date"])

        if period_days is not None:
            max_date = df_stats.select(pl.col("date").max()).item()
            min_date_period = max_date - timedelta(days=period_days)
            df_stats = df_stats.filter(pl.col("date") >= min_date_period)

        # Calculate statistics for all products vectorized
        stats_agg = df_stats.group_by("productId").agg(
            [
                pl.col("close").max().alias("highest_close"),
                pl.col("close").last().alias("latest_close"),
                pl.col("close").arg_max().alias("peak_idx"),
            ]
        )

        # Find lowest price after peak for each product
        df_with_idx = df_stats.with_columns(
            [pl.col("date").cum_count().over("productId").alias("idx")]
        )

        # Join with peak indices
        df_with_peak = df_with_idx.join(
            stats_agg.select(["productId", "peak_idx"]), on="productId", how="left"
        )

        # Filter to dates after peak and find minimum
        lowest_after_peak = (
            df_with_peak.filter(pl.col("idx") >= pl.col("peak_idx"))
            .group_by("productId")
            .agg([pl.col("close").min().alias("lowest_after_peak")])
        )

        # Combine all statistics
        all_stats = stats_agg.join(lowest_after_peak, on="productId", how="left")

        # Join volatility with statistics
        final_df = volatility_stats.join(all_stats, on="productId", how="inner")

        # Calculate drawdown and recovery metrics (vectorized)
        final_df = final_df.with_columns(
            [
                (pl.col("highest_close") - pl.col("latest_close")).alias(
                    "drawdown_amount"
                ),
                (
                    (pl.col("highest_close") - pl.col("latest_close"))
                    / pl.col("highest_close")
                    * 100
                ).alias("drawdown_percent"),
                (pl.col("latest_close") - pl.col("lowest_after_peak")).alias(
                    "recovery_amount"
                ),
                (
                    pl.when(pl.col("lowest_after_peak") > 0)
                    .then(
                        (pl.col("latest_close") - pl.col("lowest_after_peak"))
                        / pl.col("lowest_after_peak")
                        * 100
                    )
                    .otherwise(0)
                ).alias("recovery_percent"),
            ]
        )

        # Drop intermediate columns
        final_df = final_df.drop(["n_returns", "peak_idx"])

        return final_df

    def analyze(self):
        """Implementation of abstract analyze method."""
        return self.analyze_market_data()

    def analyze_market_data(self, period: Optional[Period] = None):
        """Analyze market data and display performance information.

        Args:
            period: Optional Period object to limit the analysis to
        """
        if period and period.description:
            logger.info(f"Analyzing market performance ({period.description})...")
        else:
            logger.info("Analyzing market performance (all historical data)...")

        drawdowns_df = self.calculate_drawdowns(period=period)

        if drawdowns_df.is_empty():
            logger.warning("No data found for analysis")
            return

        # Sort by drawdown percentage (descending)
        sorted_df = drawdowns_df.sort("drawdown_percent", descending=True)

        # Prepare data for tabulate
        table_data = []
        for row in sorted_df.iter_rows(named=True):
            table_data.append(
                [
                    row["productId"],
                    f"${row['highest_close']:.2f}",
                    f"${row['latest_close']:.2f}",
                    f"${row['lowest_after_peak']:.2f}",
                    f"{row['drawdown_percent']:.2f}%",
                    f"{row['recovery_percent']:.2f}%",
                ]
            )

        # Print table using tabulate (keep using print for actual output)
        headers = [
            "Product",
            "Peak $",
            "Latest $",
            "Lowest $",
            "Drawdown %",
            "Recovery %",
        ]
        logger.info("\n=== Performance Analysis ===")
        print(tabulate(table_data, headers=headers, tablefmt=TABULATE_FORMAT))

        logger.info(f"\n{CHECK_MARK_FAT} Performance analysis completed!")


# CLI functionality has been moved to main.py
# This module now only exports the MarketAnalyzer class
