#!/usr/bin/env python3
"""
Market Statistics Analysis Module

Handles covariance and correlation matrix analysis and visualization for market data.
"""

import polars as pl
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

from common.base_analyzer import BaseMarketAnalyzer
from common.constants import TRADING_DAYS_PER_YEAR, CHECK_MARK_FAT


class MarketStatistics(BaseMarketAnalyzer):
    """Handles covariance and correlation matrix analysis of market data."""

    def get_returns_polars(self, days: int) -> pl.DataFrame:
        """Get returns data using Polars (vectorized).

        Args:
            days: Number of days to retrieve data for

        Returns:
            Polars DataFrame with columns: date, productId, returns
        """
        # Fetch all data at once
        df = self.market_data.get_all_products_data_polars(volatility_days=days)

        if df.is_empty():
            return pl.DataFrame()

        # Calculate returns for all products (vectorized)
        df = df.select(["productId", "date", "close"]).sort(["productId", "date"])

        df = df.with_columns(
            [pl.col("close").pct_change().over("productId").alias("returns")]
        )

        # Drop nulls (first return for each product will be null)
        df = df.drop_nulls("returns")

        # Count non-null returns per product
        product_counts = df.group_by("productId").agg(
            [pl.col("returns").count().alias("count")]
        )

        # Filter products with at least 50% data coverage
        total_days = df.select(pl.col("date").n_unique()).item()
        threshold = total_days * 0.5
        valid_products = product_counts.filter(pl.col("count") >= threshold)[
            "productId"
        ]

        # Keep only valid products
        df = df.filter(pl.col("productId").is_in(valid_products))

        # Count how many products remain
        n_products = df.n_unique("productId")
        n_days = df.n_unique("date")
        print(
            f"Calculated returns for {n_products} products over {n_days} trading days"
        )

        return df

    def calculate_covariance_matrix_polars(self, returns_df: pl.DataFrame):
        """Calculate the covariance matrix using Polars, return as pandas for plotting.

        Args:
            returns_df: Polars DataFrame with columns: date, productId, returns

        Returns:
            Pandas DataFrame covariance matrix (for compatibility with seaborn plotting)
        """
        import pandas as pd  # Local import only for plotting compatibility

        if returns_df.is_empty():
            return pd.DataFrame()

        # Pivot to wide format for covariance calculation
        # Each product becomes a column
        returns_wide = returns_df.pivot(
            values="returns", index="date", columns="productId"
        )

        # Convert to pandas for covariance calculation (more mature implementation)
        returns_pd = returns_wide.to_pandas()

        # Calculate covariance matrix (multiply by TRADING_DAYS_PER_YEAR to annualize)
        cov_matrix = returns_pd.cov() * TRADING_DAYS_PER_YEAR

        print(
            f"Calculated {cov_matrix.shape[0]}x{cov_matrix.shape[1]} covariance matrix"
        )
        return cov_matrix

    def calculate_correlation_matrix_polars(self, returns_df: pl.DataFrame):
        """Calculate the correlation matrix using Polars, return as pandas for plotting.

        Args:
            returns_df: Polars DataFrame with columns: date, productId, returns

        Returns:
            Pandas DataFrame correlation matrix (for compatibility with seaborn plotting)
        """
        import pandas as pd  # Local import only for plotting compatibility

        if returns_df.is_empty():
            return pd.DataFrame()

        # Pivot to wide format for correlation calculation
        returns_wide = returns_df.pivot(
            values="returns", index="date", columns="productId"
        )

        # Convert to pandas for correlation calculation
        returns_pd = returns_wide.to_pandas()

        # Calculate correlation matrix
        corr_matrix = returns_pd.corr()

        print(
            f"Calculated {corr_matrix.shape[0]}x{corr_matrix.shape[1]} correlation matrix"
        )
        return corr_matrix

    def plot_matrix_heatmap(self, matrix, matrix_type: str, days: int):
        """Plot a matrix (covariance or correlation) as a heatmap."""
        # matrix is a pandas DataFrame here (from covariance/correlation calculation)
        if hasattr(matrix, "empty") and matrix.empty:
            print("No data to plot")
            return

        # Set up the plot
        plt.figure(figsize=(12, 10))

        # Configure heatmap based on matrix type
        if matrix_type.lower() == "covariance":
            cmap = "RdYlBu_r"
            center = 0
            fmt = ".4f"
            cbar_label = "Annualized Covariance"
            title = f"Covariance Matrix of Returns\n(Based on {days} days of data)"
            filename_suffix = "covariance"
        else:  # correlation
            cmap = "RdBu_r"
            center = 0
            fmt = ".3f"
            cbar_label = "Correlation Coefficient"
            title = f"Correlation Matrix of Returns\n(Based on {days} days of data)"
            filename_suffix = "correlation"

        # Create heatmap
        sns.heatmap(
            matrix,
            annot=True,
            cmap=cmap,
            center=center,
            square=True,
            fmt=fmt,
            cbar_kws={"label": cbar_label},
            vmin=-1 if matrix_type.lower() == "correlation" else None,
            vmax=1 if matrix_type.lower() == "correlation" else None,
        )

        plt.title(title, fontsize=16, fontweight="bold")
        plt.xlabel("Products", fontsize=12)
        plt.ylabel("Products", fontsize=12)

        # Rotate labels for better readability
        plt.xticks(rotation=45, ha="right")
        plt.yticks(rotation=0)

        # Adjust layout to prevent label cutoff
        plt.tight_layout()

        # Create outputs directory if it doesn't exist
        outputs_dir = Path("outputs")
        outputs_dir.mkdir(exist_ok=True)

        # Save the plot to outputs directory
        filename = outputs_dir / f"{filename_suffix}_matrix_{days}days.png"
        plt.savefig(filename, dpi=300, bbox_inches="tight")
        print(f"{matrix_type.capitalize()} matrix heatmap saved as: {filename}")

        # Show the plot
        plt.show()

    def analyze_statistics(
        self,
        days: int,
        include_covariance: bool = True,
        include_correlation: bool = True,
    ):
        """Analyze covariance and/or correlation matrices using vectorized Polars operations."""
        if not include_covariance and not include_correlation:
            print("Error: At least one of covariance or correlation must be included")
            return

        analysis_types = []
        if include_covariance:
            analysis_types.append("covariance")
        if include_correlation:
            analysis_types.append("correlation")

        print(
            f"Analyzing {' and '.join(analysis_types)} {'matrix' if len(analysis_types) == 1 else 'matrices'} for the last {days} days..."
        )

        # Get returns data using vectorized Polars operations (single query!)
        returns_df = self.get_returns_polars(days)
        if returns_df.is_empty():
            return

        # Calculate and analyze covariance matrix if requested
        if include_covariance:
            cov_matrix = self.calculate_covariance_matrix_polars(returns_df)
            if hasattr(cov_matrix, "empty") and not cov_matrix.empty:
                # Display covariance summary statistics
                print("\n=== Covariance Matrix Summary ===")
                print(f"Products analyzed: {', '.join(cov_matrix.columns)}")
                upper_triangle_cov = cov_matrix.values[
                    np.triu_indices_from(cov_matrix.values, k=1)
                ]
                print(f"Average covariance: {upper_triangle_cov.mean():.6f}")
                print(f"Maximum covariance: {upper_triangle_cov.max():.6f}")
                print(f"Minimum covariance: {upper_triangle_cov.min():.6f}")

                # Plot covariance heatmap
                self.plot_matrix_heatmap(cov_matrix, "covariance", days)

        # Calculate and analyze correlation matrix if requested
        if include_correlation:
            corr_matrix = self.calculate_correlation_matrix_polars(returns_df)
            if hasattr(corr_matrix, "empty") and not corr_matrix.empty:
                # Display correlation summary statistics
                print("\n=== Correlation Matrix Summary ===")
                print(f"Products analyzed: {', '.join(corr_matrix.columns)}")
                upper_triangle_corr = corr_matrix.values[
                    np.triu_indices_from(corr_matrix.values, k=1)
                ]
                print(f"Average correlation: {upper_triangle_corr.mean():.6f}")
                print(f"Maximum correlation: {upper_triangle_corr.max():.6f}")
                print(f"Minimum correlation: {upper_triangle_corr.min():.6f}")

                # Identify strongest positive and negative correlations
                max_corr_idx = np.unravel_index(
                    np.argmax(np.triu(corr_matrix.values, k=1)), corr_matrix.shape
                )
                min_corr_idx = np.unravel_index(
                    np.argmin(np.triu(corr_matrix.values, k=1)), corr_matrix.shape
                )

                if max_corr_idx[0] != max_corr_idx[1]:  # Ensure it's not diagonal
                    max_pair = (
                        corr_matrix.index[max_corr_idx[0]],
                        corr_matrix.columns[max_corr_idx[1]],
                    )
                    print(
                        f"Strongest positive correlation: {max_pair[0]} - {max_pair[1]} ({upper_triangle_corr.max():.3f})"
                    )

                if min_corr_idx[0] != min_corr_idx[1]:  # Ensure it's not diagonal
                    min_pair = (
                        corr_matrix.index[min_corr_idx[0]],
                        corr_matrix.columns[min_corr_idx[1]],
                    )
                    print(
                        f"Strongest negative correlation: {min_pair[0]} - {min_pair[1]} ({upper_triangle_corr.min():.3f})"
                    )

                # Plot correlation heatmap
                self.plot_matrix_heatmap(corr_matrix, "correlation", days)

        print(
            f"\n{CHECK_MARK_FAT} {' and '.join([t.capitalize() for t in analysis_types])} analysis completed!"
        )

    def analyze(self, *args, **kwargs):
        """Implementation of abstract analyze method."""
        return self.analyze_statistics(*args, **kwargs)

    def analyze_covariance(self, days: int):
        """Analyze covariance matrix only (for backward compatibility)."""
        self.analyze_statistics(
            days, include_covariance=True, include_correlation=False
        )


# CLI functionality has been moved to main.py
# This module now only exports the MarketStatistics class
