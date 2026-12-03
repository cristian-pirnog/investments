#!/usr/bin/env python3
"""
HTML Report Generation Module

Generates HTML reports with performance analysis and price plots.
"""

import os
from datetime import datetime
from typing import Dict, Optional
import matplotlib
import matplotlib.pyplot as plt
import polars as pl

from analyse_performance import MarketAnalyzer
from db_info import DatabaseInfo
from common.logging_utils import get_logger
from common.cli_utils import Period
from common.constants import TRADING_DAYS_PER_YEAR, CHECK_MARK_FAT, CROSS_MARK_COLOR
from market_data import MarketData

logger = get_logger()


class ReportGenerator:
    """Generates HTML reports with performance metrics and price plots."""

    def __init__(self, market_data: MarketData):
        """Initialize report generator.

        Args:
            db_path: Path to the SQLite database file
        """
        matplotlib.use("Agg")  # Use non-interactive backend

        self.market_data = market_data
        self.analyzer = MarketAnalyzer(market_data)
        self.db_info = DatabaseInfo(market_data)

    def filter_products(
        self, metrics: pl.DataFrame, min_drawdown: float, min_recovery: float
    ) -> pl.DataFrame:
        """Filter products based on volatility-normalized drawdown and recovery thresholds.

        Args:
            metrics: Polars DataFrame of product metrics including volatility, drawdown, and recovery
            min_drawdown: Minimum volatility-normalized drawdown to include (required)
            min_recovery: Minimum volatility-normalized recovery to include (required)

        Returns:
            Filtered Polars DataFrame with added normalized_drawdown and normalized_recovery columns
        """
        # Calculate normalized metrics (vectorized!)
        # Dividing by volatility decimal gives us a ratio: how many "volatility units" the movement was
        metrics_with_normalized = metrics.with_columns(
            [
                # Convert drawdown_percent to decimal and normalize by volatility
                (
                    (pl.col("drawdown_percent") / 100) / pl.col("volatility_decimal")
                ).alias("normalized_drawdown"),
                # Convert recovery_percent to decimal and normalize by volatility
                (
                    (pl.col("recovery_percent") / 100) / pl.col("volatility_decimal")
                ).alias("normalized_recovery"),
            ]
        )

        # Filter: Include if normalized drawdown exceeds threshold OR normalized recovery exceeds threshold
        filtered = metrics_with_normalized.filter(
            (pl.col("normalized_drawdown") >= min_drawdown)
            | (pl.col("normalized_recovery") >= min_recovery)
        )

        # Sort by normalized drawdown (descending)
        filtered = filtered.sort("normalized_drawdown", descending=True)

        return filtered

    def save_plot_to_file(
        self,
        product: str,
        output_path: str,
        period: Optional[Period] = None,
        min_drawdown: float = None,
        min_recovery: float = None,
        volatility: float = None,
        normalized_drawdown: float = None,
        normalized_recovery: float = None,
    ):
        """Generate and save a price plot to file.

        Args:
            product: Product symbol
            output_path: Path to save the plot
            period: Optional Period object to limit the plot to
            min_drawdown: Minimum normalized drawdown threshold for visualization
            min_recovery: Minimum normalized recovery threshold for visualization
            volatility: Product's annualized volatility (decimal) for threshold bands
            normalized_drawdown: Actual normalized drawdown value for this product
            normalized_recovery: Actual normalized recovery value for this product
        """
        # Get price history
        period_days = period.days if period else None
        df = self.market_data.get_product_price_history(product, days=period_days)

        if df.is_empty():
            logger.warning(f"No price data found for {product}")
            return False

        # Get performance statistics
        stats = self.market_data.get_product_statistics(product, days=period_days)

        # Create figure
        fig, ax = plt.subplots(figsize=(12, 6))

        # Title includes time period if specified
        if period and period.description:
            title = f"{product} - Price History ({period.description})"
        else:
            title = f"{product} - Price History (All Time)"
        ax.set_title(title, fontsize=14, fontweight="bold")

        # Plot closing price
        ax.plot(
            df["date"], df["close"], linewidth=2, color="#2E86AB", label="Close Price"
        )

        # Add performance markers with annotations
        if stats:
            highest_close = stats.get("highest_close", 0)
            latest_close = stats.get("latest_close", 0)
            lowest_after_peak = stats.get("lowest_after_peak", 0)

            # Find the dates for peak and lowest prices (Polars operations)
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

            latest_row = df.row(-1, named=True)

            # Mark peak price
            if peak_row is not None:
                ax.plot(
                    peak_row["date"],
                    peak_row["close"],
                    "g^",
                    markersize=10,
                    label="Peak",
                    markeredgecolor="darkgreen",
                    markeredgewidth=2,
                )
                ax.annotate(
                    f"CHF {highest_close:.2f}",
                    xy=(peak_row["date"], peak_row["close"]),
                    xytext=(10, 10),
                    textcoords="offset points",
                    fontsize=9,
                    color="darkgreen",
                    fontweight="bold",
                    bbox=dict(
                        boxstyle="round,pad=0.3",
                        facecolor="white",
                        edgecolor="darkgreen",
                        alpha=0.8,
                    ),
                )

            # Mark lowest price
            if lowest_row is not None:
                ax.plot(
                    lowest_row["date"],
                    lowest_row["close"],
                    "rv",
                    markersize=10,
                    label="Lowest",
                    markeredgecolor="darkred",
                    markeredgewidth=2,
                )
                ax.annotate(
                    f"CHF {lowest_after_peak:.2f}",
                    xy=(lowest_row["date"], lowest_row["close"]),
                    xytext=(10, -15),
                    textcoords="offset points",
                    fontsize=9,
                    color="darkred",
                    fontweight="bold",
                    bbox=dict(
                        boxstyle="round,pad=0.3",
                        facecolor="white",
                        edgecolor="darkred",
                        alpha=0.8,
                    ),
                )

            # Mark latest price
            ax.plot(
                latest_row["date"],
                latest_row["close"],
                "o",
                color="gold",
                markersize=7,
                label="Latest",
                markeredgecolor="orange",
                markeredgewidth=2,
            )
            ax.annotate(
                f"CHF {latest_close:.2f}",
                xy=(latest_row["date"], latest_row["close"]),
                xytext=(-50, 10),
                textcoords="offset points",
                fontsize=9,
                color="orange",
                fontweight="bold",
                bbox=dict(
                    boxstyle="round,pad=0.3",
                    facecolor="white",
                    edgecolor="orange",
                    alpha=0.8,
                ),
            )

            # Add threshold bands only if the threshold was breached
            if (
                min_drawdown is not None
                and volatility is not None
                and peak_row is not None
                and normalized_drawdown is not None
                and normalized_drawdown >= min_drawdown
            ):
                # Calculate minimum drawdown threshold price
                drawdown_threshold_price = highest_close * (
                    1 - min_drawdown * volatility
                )
                ax.axhline(
                    y=drawdown_threshold_price,
                    color="red",
                    linestyle="--",
                    linewidth=1.5,
                    alpha=0.6,
                    label="Min Drawdown Threshold",
                )
                # Add subtle band
                ax.axhspan(
                    drawdown_threshold_price, highest_close, alpha=0.1, color="red"
                )

            if (
                min_recovery is not None
                and volatility is not None
                and lowest_row is not None
                and normalized_recovery is not None
                and normalized_recovery >= min_recovery
            ):
                # Calculate minimum recovery threshold price
                recovery_threshold_price = lowest_after_peak * (
                    1 + min_recovery * volatility
                )
                ax.axhline(
                    y=recovery_threshold_price,
                    color="green",
                    linestyle="--",
                    linewidth=1.5,
                    alpha=0.6,
                    label="Min Recovery Threshold",
                )
                # Add subtle band
                ax.axhspan(
                    lowest_after_peak,
                    recovery_threshold_price,
                    alpha=0.1,
                    color="green",
                )

        ax.set_xlabel("Date", fontsize=11)
        ax.set_ylabel("Price (CHF)", fontsize=11)
        ax.grid(True, alpha=0.3, linestyle="--")
        ax.legend(loc="best", framealpha=0.9, fontsize=9)
        plt.tight_layout()
        plt.savefig(output_path, dpi=100, bbox_inches="tight")
        plt.close(fig)

        return True

    def _get_date_range(self, period: Optional[Period] = None) -> tuple:
        """Get the date range for the report.

        Args:
            period: Optional Period object to limit the date range

        Returns:
            Tuple of (start_date, end_date) as strings, or (None, None) if no data
        """
        cursor = self.market_data.conn.cursor()

        if period and period.days:
            # Get date range for the specified period
            cursor.execute(
                """
                SELECT 
                    MIN(date) as start_date,
                    MAX(date) as end_date
                FROM market_data
                WHERE date >= date('now', '-' || ? || ' days')
            """,
                (period.days,),
            )
        else:
            # Get full date range
            cursor.execute("""
                SELECT 
                    MIN(date) as start_date,
                    MAX(date) as end_date
                FROM market_data
            """)

        result = cursor.fetchone()
        if result and result[0] and result[1]:
            return (result[0], result[1])
        return (None, None)

    def generate_html_report(
        self,
        output_file: str,
        min_drawdown: float,
        min_recovery: float,
        period: Optional[Period] = None,
    ):
        """Generate HTML report with performance analysis and plots.

        Args:
            output_file: Path to output HTML file
            min_drawdown: Minimum volatility-normalized drawdown to include products
            min_recovery: Minimum volatility-normalized recovery to include products
            period: Optional Period object to limit analysis to
        """
        logger.info("Generating HTML report...")

        # Get metrics including volatility (always use TRADING_DAYS_PER_YEAR days for volatility calculation)
        metrics_df = self.analyzer.calculate_volatilities(
            period=period, volatility_days=TRADING_DAYS_PER_YEAR
        )

        if metrics_df.is_empty():
            logger.warning("No data found for analysis")
            return

        # Filter products based on volatility-normalized drawdown and recovery
        filtered_df = self.filter_products(metrics_df, min_drawdown, min_recovery)

        if filtered_df.is_empty():
            logger.warning(
                f"No products meet the criteria (normalized drawdown >= {min_drawdown} or normalized recovery >= {min_recovery})"
            )
            return

        logger.info(f"Found {len(filtered_df)} products meeting criteria")

        # Create output directory for plots
        output_dir = os.path.dirname(output_file) or "."
        plots_dir = os.path.join(output_dir, "plots")
        os.makedirs(plots_dir, exist_ok=True)

        # Generate plots and collect data
        plot_files = {}
        for row in filtered_df.iter_rows(named=True):
            product = row["productId"]
            logger.info(f"Generating plot for {product}...", keep=True)
            plot_filename = f"{product.replace('.', '_')}.png"
            plot_path = os.path.join(plots_dir, plot_filename)

            # Pass threshold parameters and actual normalized values for visualization
            if self.save_plot_to_file(
                product,
                plot_path,
                period,
                min_drawdown=min_drawdown,
                min_recovery=min_recovery,
                volatility=row["volatility_decimal"],
                normalized_drawdown=row["normalized_drawdown"],
                normalized_recovery=row["normalized_recovery"],
            ):
                plot_files[product] = os.path.join("plots", plot_filename)
                logger.info(f"\t{CHECK_MARK_FAT}")
            else:
                logger.info("\t⚠️  No data")

        # Get date range from the database
        date_range = self._get_date_range(period)

        # Get database check results
        check_df, expected_date = self.db_info.get_check_results()

        # Generate HTML
        period_desc = period.description if period else None
        html_content = self._generate_html(
            filtered_df,
            plot_files,
            min_drawdown,
            min_recovery,
            period_desc,
            date_range,
            check_df,
            expected_date,
        )

        # Write to file
        with open(output_file, "w") as f:
            f.write(html_content)

        logger.info(f"\n{CHECK_MARK_FAT} Report generated: {output_file}")
        logger.info(f"   Products included: {len(filtered_df)}")
        logger.info(f"   Plots generated: {len(plot_files)}")

    def _generate_html(
        self,
        products_df: pl.DataFrame,
        plot_files: Dict[str, str],
        min_drawdown: float = None,
        min_recovery: float = None,
        period_desc: str = None,
        date_range: tuple = None,
        check_df: pl.DataFrame = None,
        expected_date=None,
    ) -> str:
        """Generate HTML content for the report.

        Args:
            products_df: Polars DataFrame with product data
            plot_files: Dictionary mapping product to plot file path
            min_drawdown: Minimum normalized drawdown threshold used
            min_recovery: Minimum normalized recovery threshold used
            period_desc: Period description
            date_range: Tuple of (start_date, end_date) as strings
            check_df: DataFrame with database check results
            expected_date: Expected date for latest data

        Returns:
            HTML content as string
        """
        # Build filter criteria description
        criteria = []
        if min_drawdown is not None:
            criteria.append(f"Normalized Drawdown ≥ {min_drawdown:.2f}")
        if min_recovery is not None:
            criteria.append(f"Normalized Recovery ≥ {min_recovery:.2f}")
        criteria_str = " or ".join(criteria) if criteria else "All products"

        period_str = period_desc if period_desc else "All historical data"

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Market Performance Report</title>
    <style>
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }}
        .header h1 {{
            margin: 0 0 10px 0;
            font-size: 2.5em;
        }}
        .header .meta {{
            opacity: 0.9;
            font-size: 1.1em;
        }}
        .summary {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            margin-bottom: 30px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .summary h2 {{
            margin-top: 0;
            color: #333;
        }}
        table {{
            width: 100%;
            border-collapse: collapse;
            background: white;
            border-radius: 8px;
            overflow: hidden;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        th {{
            background: #667eea;
            color: white;
            padding: 15px;
            text-align: left;
            font-weight: 600;
        }}
        td {{
            padding: 12px 15px;
            border-bottom: 1px solid #f0f0f0;
        }}
        tr:hover {{
            background-color: #f8f9fa;
        }}
        .product-section {{
            background: white;
            padding: 25px;
            margin: 30px 0;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        .product-section h2 {{
            color: #667eea;
            margin-top: 0;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }}
        .product-stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin: 20px 0;
        }}
        .stat-box {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 6px;
            border-left: 4px solid #667eea;
        }}
        .stat-label {{
            font-size: 0.9em;
            color: #666;
            margin-bottom: 5px;
        }}
        .stat-value {{
            font-size: 1.3em;
            font-weight: bold;
            color: #333;
        }}
        .plot-container {{
            margin: 20px 0;
            text-align: center;
        }}
        .plot-container img {{
            max-width: 100%;
            height: auto;
            border-radius: 8px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .drawdown-high {{ color: #dc3545; }}
        .drawdown-low {{ color: #28a745; }}
        .recovery-high {{ color: #28a745; }}
        .footer {{
            text-align: center;
            margin-top: 40px;
            padding: 20px;
            color: #666;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="header">
        <h1>📊 Market Performance Report</h1>
        <div class="meta">
            <div>Generated: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</div>
            <div>Period: {period_str}</div>
            {f"<div>Date Range: {date_range[0]} to {date_range[1]}</div>" if date_range and date_range[0] else ""}
            <div>Filter: {criteria_str}</div>
        </div>
    </div>
    
    <div class="summary">
        <h2>Performance Summary</h2>
        <table>
            <thead>
                <tr>
                    <th>Product</th>
                    <th>Volatility (1Y)</th>
                    <th>Peak Price</th>
                    <th>Latest Price</th>
                    <th>Lowest Price</th>
                    <th>Drawdown %</th>
                    <th>Normalized DD</th>
                    <th>Recovery %</th>
                    <th>Normalized Rec</th>
                </tr>
            </thead>
            <tbody>
"""

        # Add table rows
        for row in products_df.iter_rows(named=True):
            product = row["productId"]

            # Color volatility cell based on magnitude
            if row["volatility_percent"] >= 40:
                volatility_style = 'style="background-color: #fff3e0; color: #e65100; font-weight: bold;"'
            elif row["volatility_percent"] >= 25:
                volatility_style = 'style="background-color: #e3f2fd; color: #1976d2; font-weight: bold;"'
            else:
                volatility_style = 'style="color: #000;"'

            # Color drawdown cell red if significant
            if row["drawdown_percent"] >= 15:
                drawdown_style = 'style="background-color: #ffebee; color: #c62828;"'
            elif row["drawdown_percent"] >= 10:
                drawdown_style = 'style="color: #e57373;"'
            else:
                drawdown_style = 'style="color: #000;"'

            # Color normalized drawdown based on threshold
            if row["normalized_drawdown"] >= min_drawdown * 1.5:
                norm_dd_style = 'style="background-color: #ffebee; color: #c62828; font-weight: bold;"'
            elif row["normalized_drawdown"] >= min_drawdown:
                norm_dd_style = 'style="color: #e57373; font-weight: bold;"'
            else:
                norm_dd_style = 'style="color: #000;"'

            # Color recovery cell green if significant
            if row["recovery_percent"] >= 20:
                recovery_style = 'style="background-color: #e8f5e9; color: #2e7d32;"'
            elif row["recovery_percent"] >= 10:
                recovery_style = 'style="color: #66bb6a;"'
            else:
                recovery_style = 'style="color: #000;"'

            # Color normalized recovery based on threshold
            if row["normalized_recovery"] >= min_recovery * 1.5:
                norm_rec_style = 'style="background-color: #e8f5e9; color: #2e7d32; font-weight: bold;"'
            elif row["normalized_recovery"] >= min_recovery:
                norm_rec_style = 'style="color: #66bb6a; font-weight: bold;"'
            else:
                norm_rec_style = 'style="color: #000;"'

            html += f"""                <tr>
                    <td><strong>{product}</strong></td>
                    <td {volatility_style}>{row["volatility_percent"]:.2f}%</td>
                    <td>CHF {row["highest_close"]:.2f}</td>
                    <td>CHF {row["latest_close"]:.2f}</td>
                    <td>CHF {row["lowest_after_peak"]:.2f}</td>
                    <td {drawdown_style}>{row["drawdown_percent"]:.2f}%</td>
                    <td {norm_dd_style}><strong>{row["normalized_drawdown"]:.2f}</strong></td>
                    <td {recovery_style}>{row["recovery_percent"]:.2f}%</td>
                    <td {norm_rec_style}><strong>{row["normalized_recovery"]:.2f}</strong></td>
                </tr>
"""

        html += """            </tbody>
        </table>
    </div>
"""

        # Add database check section
        if check_df is not None and not check_df.is_empty():
            outdated_df = check_df.filter(pl.col("Current") == CROSS_MARK_COLOR)
            total_products = len(check_df)
            outdated_count = len(outdated_df)
            up_to_date_count = total_products - outdated_count

            status_color = "#28a745" if outdated_count == 0 else "#dc3545"
            status_text = (
                "All products up-to-date!"
                if outdated_count == 0
                else f"{outdated_count} product(s) need updating"
            )

            html += f"""
    <div class="summary">
        <h2>📊 Database Status Check</h2>
        <p><strong>Expected last date (previous work day):</strong> {expected_date.strftime("%Y-%m-%d") if expected_date else "N/A"}</p>
        <p style="font-size: 1.2em; color: {status_color}; font-weight: bold;">
            ✓ {up_to_date_count} / {total_products} products up-to-date • {status_text}
        </p>
"""

            if outdated_count > 0:
                html += """
        <table>
            <thead>
                <tr>
                    <th>Product</th>
                    <th>Last Date</th>
                    <th>Status</th>
                    <th>Days Behind</th>
                </tr>
            </thead>
            <tbody>
"""
                for row in outdated_df.iter_rows(named=True):
                    days_behind = (
                        (expected_date - row["Last Date"]).days
                        if expected_date and row["Last Date"]
                        else "N/A"
                    )
                    html += f"""                <tr>
                    <td><strong>{row["Product"]}</strong></td>
                    <td>{row["Last Date"]}</td>
                    <td style="color: #dc3545;">⚠️ Needs Update</td>
                    <td>{days_behind} day(s)</td>
                </tr>
"""
                html += """            </tbody>
        </table>
"""

            html += """    </div>
"""

        html += """    
    <h2 style="margin: 40px 0 20px 0; color: #333;">Product Details</h2>
"""

        # Add individual product sections with plots
        for row in products_df.iter_rows(named=True):
            product = row["productId"]
            if product in plot_files:
                html += f"""
    <div class="product-section">
        <h2>{product}</h2>
        
        <div class="product-stats">
            <div class="stat-box">
                <div class="stat-label">Annualized Volatility (1Y)</div>
                <div class="stat-value" style="color: #1976d2;">{row["volatility_percent"]:.2f}%</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Drawdown</div>
                <div class="stat-value" style="color: #dc3545;">{row["drawdown_percent"]:.2f}%</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Normalized Drawdown</div>
                <div class="stat-value" style="color: #c62828;">{row["normalized_drawdown"]:.2f}</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Recovery</div>
                <div class="stat-value" style="color: #28a745;">{row["recovery_percent"]:.2f}%</div>
            </div>
            <div class="stat-box">
                <div class="stat-label">Normalized Recovery</div>
                <div class="stat-value" style="color: #2e7d32;">{row["normalized_recovery"]:.2f}</div>
            </div>
        </div>
        
        <div class="plot-container">
            <img src="{plot_files[product]}" alt="{product} price chart">
        </div>
    </div>
"""

        html += """
    <div class="footer">
        <p>Generated by Market Watcher • Performance metrics based on historical closing prices</p>
    </div>
</body>
</html>
"""

        return html


# CLI functionality has been moved to main.py
