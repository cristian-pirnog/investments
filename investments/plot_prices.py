#!/usr/bin/env python3
"""
Price Plotting Module

Handles plotting of price history for products.
"""

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from typing import Optional, Tuple
import sys
import re

from market_data import MarketData
from common.logging_utils import get_logger

logger = get_logger()


def parse_period(period_str: str) -> Tuple[int, str]:
    """Parse a period string like '1y', '6m', '90d' into days and description.
    
    Args:
        period_str: Period string with format: <number><suffix>
                   Suffixes: y (years), m (months), d (days)
    
    Returns:
        Tuple of (days, description) where description is a human-readable string
        
    Raises:
        ValueError: If the period string format is invalid
    """
    if not period_str:
        return None, None
    
    # Parse the period string
    match = re.match(r'^(\d+)([ymd])$', period_str.lower())
    if not match:
        raise ValueError(f"Invalid period format: '{period_str}'. Use format like '1y', '6m', or '90d'")
    
    value, suffix = match.groups()
    value = int(value)
    
    if suffix == 'y':
        days = value * 365
        description = f"Last {value} Year{'s' if value > 1 else ''}"
    elif suffix == 'm':
        days = value * 30  # Approximate month as 30 days
        description = f"Last {value} Month{'s' if value > 1 else ''}"
    elif suffix == 'd':
        days = value
        description = f"Last {value} Day{'s' if value > 1 else ''}"
    else:
        raise ValueError(f"Invalid period suffix: '{suffix}'. Use 'y' (years), 'm' (months), or 'd' (days)")
    
    return days, description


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
                selection = input("Select a product (by number or name, 'q' to quit): ").strip()
                
                if selection.lower() == 'q':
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
                    # Not a number, try to match product name
                    # Check for exact match (case-insensitive)
                    for product in products:
                        if product.upper() == selection.upper():
                            return product
                    
                    # Check for partial match
                    matches = [p for p in products if selection.upper() in p.upper()]
                    if len(matches) == 1:
                        return matches[0]
                    elif len(matches) > 1:
                        print(f"Ambiguous selection. Matches: {', '.join(matches)}")
                        continue
                    else:
                        print(f"Product '{selection}' not found")
                        continue
                        
            except (KeyboardInterrupt, EOFError):
                print("\nCancelled")
                return None
    
    def plot_product_prices(self, product: str, period_days: int = None, period_desc: str = None):
        """Plot price history for a product.
        
        Args:
            product: Product symbol to plot
            period_days: Optional number of days to limit the plot to
            period_desc: Optional human-readable description of the period
        """
        logger.debug(f"Fetching price data for {product}...")
        
        # Get price history
        df = self.market_data.get_product_price_history(product, days=period_days)
        
        if df.empty:
            logger.warning(f"No price data found for {product}")
            return
        
        logger.debug(f"Plotting {len(df)} data points from {df['date'].min().strftime('%Y-%m-%d')} to {df['date'].max().strftime('%Y-%m-%d')}")
        
        # Get performance statistics
        stats = self.market_data.get_product_statistics(product, days=period_days)
        
        # Create figure with subplots
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8), gridspec_kw={'height_ratios': [3, 1]})
        
        # Title includes time period if specified
        if period_desc:
            title = f'{product} - Price History ({period_desc})'
        else:
            title = f'{product} - Price History (All Time)'
        fig.suptitle(title, fontsize=16, fontweight='bold')
        
        # Plot closing price
        ax1.plot(df['date'], df['close'], linewidth=2, color='#2E86AB', label='Close Price')
        # ax1.fill_between(df['date'], df['low'], df['high'], alpha=0.2, color='#A23B72', label='Daily Range')
        ax1.set_ylabel('Price ($)', fontsize=12, fontweight='bold')
        ax1.grid(True, alpha=0.3, linestyle='--')
        ax1.legend(loc='best', framealpha=0.9)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax1.xaxis.set_major_locator(mdates.MonthLocator(interval=max(1, len(df) // 365)))
        
        # Add current price marker and annotation
        latest_price = df['close'].iloc[-1]
        latest_date = df['date'].iloc[-1]
        ax1.plot(latest_date, latest_price, 'o', color='gold', markersize=7, 
                label='Latest', markeredgecolor='orange', markeredgewidth=2, zorder=5)
        ax1.annotate(f'${latest_price:.2f}',
                    xy=(latest_date, latest_price),
                    xytext=(10, 0), textcoords='offset points',
                    fontsize=10, fontweight='bold',
                    bbox=dict(boxstyle='round,pad=0.5', facecolor='yellow', alpha=0.7))
        
        # Add performance statistics box and markers
        if stats:
            highest_close = stats.get('highest_close', 0)
            latest_close = stats.get('latest_close', 0)
            lowest_after_peak = stats.get('lowest_after_peak', 0)
            
            # Calculate metrics
            if highest_close > 0:
                drawdown_amount = highest_close - latest_close
                drawdown_pct = (drawdown_amount / highest_close) * 100
                
                if lowest_after_peak and lowest_after_peak < latest_close:
                    recovery_amount = latest_close - lowest_after_peak
                    recovery_pct = (recovery_amount / (highest_close - lowest_after_peak)) * 100
                else:
                    recovery_pct = 0.0
                
                # Find the dates for peak and lowest prices in the dataframe
                peak_row = df[df['close'] == highest_close].iloc[0] if not df[df['close'] == highest_close].empty else None
                lowest_row = df[df['close'] == lowest_after_peak].iloc[0] if lowest_after_peak and not df[df['close'] == lowest_after_peak].empty else None
                
                # Mark peak price on the plot
                if peak_row is not None:
                    ax1.plot(peak_row['date'], peak_row['close'], 'g^', markersize=12, 
                            label='Peak', markeredgecolor='darkgreen', markeredgewidth=2)
                    ax1.annotate(f'Peak\n${peak_row["close"]:.2f}',
                               xy=(peak_row['date'], peak_row['close']),
                               xytext=(0, 20), textcoords='offset points',
                               fontsize=9, ha='center',
                               bbox=dict(boxstyle='round,pad=0.4', facecolor='lightgreen', alpha=0.8),
                               arrowprops=dict(arrowstyle='->', color='darkgreen', lw=1.5))
                
                # Mark lowest price on the plot
                if lowest_row is not None:
                    ax1.plot(lowest_row['date'], lowest_row['close'], 'rv', markersize=12,
                            label='Lowest', markeredgecolor='darkred', markeredgewidth=2)
                    ax1.annotate(f'Lowest\n${lowest_row["close"]:.2f}',
                               xy=(lowest_row['date'], lowest_row['close']),
                               xytext=(0, -30), textcoords='offset points',
                               fontsize=9, ha='center',
                               bbox=dict(boxstyle='round,pad=0.4', facecolor='lightcoral', alpha=0.8),
                               arrowprops=dict(arrowstyle='->', color='darkred', lw=1.5))
                
                # Update legend to include markers
                ax1.legend(loc='best', framealpha=0.9)
                
                # Create statistics text
                stats_text = (
                    f"Performance Metrics\n"
                    f"{'='*20}\n"
                    f"Peak Price:    ${highest_close:>8.2f}\n"
                    f"Latest Price:  ${latest_close:>8.2f}\n"
                    f"Lowest Price:  ${lowest_after_peak:>8.2f}\n"
                    f"Drawdown:      {drawdown_pct:>7.2f}%\n"
                    f"Recovery:      {recovery_pct:>7.2f}%"
                )
                
                # Add text box to plot
                props = dict(boxstyle='round', facecolor='wheat', alpha=0.8)
                ax1.text(0.02, 0.98, stats_text, transform=ax1.transAxes,
                        fontsize=9, verticalalignment='top', family='monospace',
                        bbox=props)
        
        # Plot volume
        colors = ['green' if df['close'].iloc[i] >= df['open'].iloc[i] else 'red' 
                 for i in range(len(df))]
        ax2.bar(df['date'], df['volume'], color=colors, alpha=0.6, width=1)
        ax2.set_ylabel('Volume', fontsize=12, fontweight='bold')
        ax2.set_xlabel('Date', fontsize=12, fontweight='bold')
        ax2.grid(True, alpha=0.3, linestyle='--', axis='y')
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m'))
        ax2.xaxis.set_major_locator(mdates.MonthLocator(interval=max(1, len(df) // 365)))
        
        # Rotate date labels
        plt.setp(ax1.xaxis.get_majorticklabels(), rotation=45, ha='right')
        plt.setp(ax2.xaxis.get_majorticklabels(), rotation=45, ha='right')
        
        # Adjust layout and display
        plt.tight_layout()
        logger.info("Displaying plot... (close the plot window to continue)")
        plt.show()


def plot_prices_cmd(product: Optional[str], db_path: str, period: str = None):
    """Command function to plot product prices.
    
    Args:
        product: Optional product symbol. If None, prompt user for selection
        db_path: Path to the database file
        period: Optional period string (e.g., '1y', '6m', '90d')
    """
    market_data = MarketData(db_path)
    market_data.connect_db()
    
    try:
        # Parse period if provided
        period_days, period_desc = None, None
        if period:
            try:
                period_days, period_desc = parse_period(period)
            except ValueError as e:
                logger.error(str(e))
                sys.exit(1)
        
        plotter = PricePlotter(market_data)
        
        # If no product specified, let user select interactively
        if not product:
            product = plotter.select_product_interactively()
            if not product:
                logger.debug("No product selected")
                return
        else:
            # Verify product exists
            all_products = market_data.get_all_products()
            if product not in all_products:
                logger.error(f"Product '{product}' not found in database")
                logger.debug(f"Available products: {', '.join(sorted(all_products))}")
                sys.exit(1)
        
        # Plot the product
        plotter.plot_product_prices(product, period_days, period_desc)
        logger.debug("✅ Plot completed!")
        
    finally:
        market_data.close()
