#!/usr/bin/env python3
"""
Price Plotting Module

Handles plotting of price history for products.
"""

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from typing import Optional
import sys
from difflib import get_close_matches

from tabulate import tabulate

from market_data import MarketData
from common.logging_utils import get_logger
from common.cli_utils import Period
from common.constants import CHECK_MARK_FAT, TABULATE_FORMAT

logger = get_logger()


def resolve_product_name(product_input: str, all_products: list) -> Optional[str]:
    """Resolve a product name using exact match, case-insensitive match, or fuzzy matching.

    Args:
        product_input: User input for product name
        all_products: List of all available product names

    Returns:
        Resolved product name, or None if user cancels
    """
    # Try exact match first
    if product_input in all_products:
        return product_input

    # Try case-insensitive exact match
    product_upper = product_input.upper()
    for p in all_products:
        if p.upper() == product_upper:
            return p

    # Try fuzzy matching
    upper_to_original = {p.upper(): p for p in all_products}
    upper_products = list(upper_to_original.keys())

    # Find close matches in uppercase
    close_matches_upper = get_close_matches(
        product_upper, upper_products, n=5, cutoff=0.5
    )

    # Convert back to original case
    close_matches = [upper_to_original[m] for m in close_matches_upper]

    if not close_matches:
        return None

    # If only one match, use it
    if len(close_matches) == 1:
        return close_matches[0]

    # Multiple matches - let user choose
    logger.info(f"Product '{product_input}' not found. Did you mean one of these?")
    for i, match in enumerate(close_matches, 1):
        logger.info(f"  {i}. {match}")

    try:
        choice = input(
            "\nEnter the number of your choice (or press Enter to cancel): "
        ).strip()
        if choice:
            idx = int(choice) - 1
            if 0 <= idx < len(close_matches):
                return close_matches[idx]
            else:
                logger.error("Invalid selection")
                return None
        else:
            return None
    except (ValueError, KeyboardInterrupt, EOFError):
        if isinstance(sys.exc_info()[0], (KeyboardInterrupt, EOFError)):
            print("\nCancelled")
        return None


class PricePlotter:
    """Handles price plotting for products."""

    def __init__(self, market_data: MarketData):
        """Initialize PricePlotter with market data instance.

        Args:
            market_data: MarketData instance for database access
        """
        self.market_data = market_data

    def select_product_interactively(self) -> Optional[str]:
        """Display list of products and prompt user to select one.

        Returns:
            Selected product symbol, or None if cancelled
        """
        products = sorted(self.market_data.get_all_products())

        if not products:
            logger.warning("No products found in database")
            return None

        # Display products with indices
        print("\n=== Available Products ===")
        for i, product in enumerate(products, 1):
            print(f"{i:3d}. {product}")
        print()

        # Get user selection
        while True:
            try:
                selection = input(
                    "Select a product (by number or name, 'q' to quit): "
                ).strip()

                if selection.lower() == "q":
                    return None

                # Try to parse as index
                try:
                    idx = int(selection)
                    if 1 <= idx <= len(products):
                        return products[idx - 1]
                    else:
                        print(f"Please enter a number between 1 and {len(products)}")
                        continue
                except ValueError:
                    # Not a number, try to match product name using fuzzy matching
                    resolved = resolve_product_name(selection, products)
                    if resolved:
                        return resolved
                    else:
                        print(f"Product '{selection}' not found or selection cancelled")
                        continue

            except (KeyboardInterrupt, EOFError):
                print("\nCancelled")
                return None

    def plot_product_prices(self, product: str, period: Optional[Period] = None):
        """Plot price history for a product.

        Args:
            product: Product symbol to plot
            period: Optional Period object to limit the plot to
        """
        logger.debug(f"Fetching price data for {product}...")

        # Get price history
        period_days = period.days if period else None
        df = self.market_data.get_product_price_history(product, days=period_days)

        if df.is_empty():
            logger.warning(f"No price data found for {product}")
            return

        # print(tabulate(df.transpose(), tablefmt=TABULATE_FORMAT, headers=df.columns))

        logger.debug(
            f"Plotting {len(df)} data points from {df['date'].min().strftime('%Y-%m-%d') if not df.is_empty() else 'N/A'} to {df['date'].max().strftime('%Y-%m-%d') if not df.is_empty() else 'N/A'}"
        )

        # Get performance statistics
        stats = self.market_data.get_product_statistics(product, days=period_days)

        # Create figure with subplots
        fig, (ax1, ax2) = plt.subplots(
            2, 1, figsize=(12, 8), gridspec_kw={"height_ratios": [3, 1]}
        )

        # Title includes time period if specified
        if period and period.description:
            title = f"{product} - Price History ({period.description})"
        else:
            title = f"{product} - Price History (All Time)"
        fig.suptitle(title, fontsize=16, fontweight="bold")

        # Plot closing price
        ax1.plot(
            df["date"], df["close"], linewidth=2, color="#2E86AB", label="Close Price"
        )
        # ax1.fill_between(df['date'], df['low'], df['high'], alpha=0.2, color='#A23B72', label='Daily Range')
        ax1.set_ylabel("Price (CHF)", fontsize=12, fontweight="bold")
        ax1.grid(True, alpha=0.3, linestyle="--")
        ax1.legend(loc="best", framealpha=0.9)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        ax1.xaxis.set_major_locator(
            mdates.MonthLocator(interval=max(1, len(df) // 365))
        )

        # Add current price marker and annotation
        latest_price = df["close"][-1]
        latest_date = df["date"][-1]
        ax1.plot(
            latest_date,
            latest_price,
            "o",
            color="gold",
            markersize=7,
            label="Latest",
            markeredgecolor="orange",
            markeredgewidth=2,
            zorder=5,
        )
        ax1.annotate(
            f"CHF {latest_price:.2f}",
            xy=(latest_date, latest_price),
            xytext=(10, 0),
            textcoords="offset points",
            fontsize=10,
            fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="yellow", alpha=0.7),
        )

        # Add performance statistics box and markers
        if stats:
            highest_close = stats.get("highest_close", 0)
            latest_close = stats.get("latest_close", 0)
            lowest_after_peak = stats.get("lowest_after_peak", 0)

            # Calculate metrics
            if highest_close > 0:
                drawdown_amount = highest_close - latest_close
                drawdown_pct = (drawdown_amount / highest_close) * 100

                if lowest_after_peak and lowest_after_peak < latest_close:
                    recovery_amount = latest_close - lowest_after_peak
                    recovery_pct = (
                        recovery_amount / (highest_close - lowest_after_peak)
                    ) * 100
                else:
                    recovery_pct = 0.0

                # Find the dates for peak and lowest prices in the dataframe (Polars operations)
                import polars as pl

                peak_filtered = df.filter(pl.col("close") == highest_close)
                peak_row = (
                    peak_filtered.row(0, named=True)
                    if not peak_filtered.is_empty()
                    else None
                )

                lowest_filtered = (
                    df.filter(pl.col("close") == lowest_after_peak)
                    if lowest_after_peak
                    else pl.DataFrame()
                )
                lowest_row = (
                    lowest_filtered.row(0, named=True)
                    if not lowest_filtered.is_empty()
                    else None
                )

                # Mark peak price on the plot
                if peak_row is not None:
                    ax1.plot(
                        peak_row["date"],
                        peak_row["close"],
                        "g^",
                        markersize=12,
                        label="Peak",
                        markeredgecolor="darkgreen",
                        markeredgewidth=2,
                    )
                    ax1.annotate(
                        f"Peak\nCHF {peak_row['close']:.2f}",
                        xy=(peak_row["date"], peak_row["close"]),
                        xytext=(0, 20),
                        textcoords="offset points",
                        fontsize=9,
                        ha="center",
                        bbox=dict(
                            boxstyle="round,pad=0.4", facecolor="lightgreen", alpha=0.8
                        ),
                        arrowprops=dict(arrowstyle="->", color="darkgreen", lw=1.5),
                    )

                # Mark lowest price on the plot
                if lowest_row is not None:
                    ax1.plot(
                        lowest_row["date"],
                        lowest_row["close"],
                        "rv",
                        markersize=12,
                        label="Lowest",
                        markeredgecolor="darkred",
                        markeredgewidth=2,
                    )
                    ax1.annotate(
                        f"Lowest\nCHF {lowest_row['close']:.2f}",
                        xy=(lowest_row["date"], lowest_row["close"]),
                        xytext=(0, -30),
                        textcoords="offset points",
                        fontsize=9,
                        ha="center",
                        bbox=dict(
                            boxstyle="round,pad=0.4", facecolor="lightcoral", alpha=0.8
                        ),
                        arrowprops=dict(arrowstyle="->", color="darkred", lw=1.5),
                    )

                # Update legend to include markers
                ax1.legend(loc="best", framealpha=0.9)

                # Create statistics text
                stats_text = (
                    f"Performance Metrics\n"
                    f"{'=' * 20}\n"
                    f"Peak Price:    CHF {highest_close:>8.2f}\n"
                    f"Latest Price:  CHF {latest_close:>8.2f}\n"
                    f"Lowest Price:  CHF {lowest_after_peak:>8.2f}\n"
                    f"Drawdown:      {drawdown_pct:>7.2f}%\n"
                    f"Recovery:      {recovery_pct:>7.2f}%"
                )

                # Add text box to plot
                props = dict(boxstyle="round", facecolor="wheat", alpha=0.8)
                ax1.text(
                    0.02,
                    0.98,
                    stats_text,
                    transform=ax1.transAxes,
                    fontsize=9,
                    verticalalignment="top",
                    family="monospace",
                    bbox=props,
                )

        # Plot volume
        colors = [
            "green" if df["close"][i] >= df["open"][i] else "red"
            for i in range(len(df))
        ]
        ax2.bar(df["date"], df["volume"], color=colors, alpha=0.6, width=1)
        ax2.set_ylabel("Volume", fontsize=12, fontweight="bold")
        ax2.set_xlabel("Date", fontsize=12, fontweight="bold")
        ax2.grid(True, alpha=0.3, linestyle="--", axis="y")
        ax2.xaxis.set_major_formatter(mdates.DateFormatter("%Y-%m"))
        ax2.xaxis.set_major_locator(
            mdates.MonthLocator(interval=max(1, len(df) // 365))
        )

        # Rotate date labels
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha="right")
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha="right")

        # Adjust layout and display
        plt.tight_layout()
        logger.info("Displaying plot... (close the plot window to continue)")
        plt.show()


def plot_prices_cmd(
    market_data: MarketData, product: Optional[str], period: Optional[Period] = None
):
    """Command function to plot product prices.

    Args:
        product: Optional product symbol. If None, prompt user for selection
        db_path: Path to the database file
        period: Optional Period object to limit the plot to
    """
    plotter = PricePlotter(market_data)

    # If no product specified, let user select interactively
    if not product:
        product = plotter.select_product_interactively()
        if not product:
            logger.debug("No product selected")
            return
    else:
        # Verify product exists and resolve using fuzzy matching if needed
        all_products = market_data.get_all_products()
        original_product = product
        resolved_product = resolve_product_name(product, all_products)

        if resolved_product:
            product = resolved_product
            if product != original_product:
                logger.info(f"Selected: {product}\n")
        else:
            logger.error(f"Product '{product}' not found in database")
            logger.debug(f"Available products: {', '.join(sorted(all_products))}")
            sys.exit(1)

    # Plot the product
    plotter.plot_product_prices(product, period)
    logger.debug(f"{CHECK_MARK_FAT} Plot completed!")
