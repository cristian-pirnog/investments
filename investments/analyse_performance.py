#!/usr/bin/env python3
"""
Analyse Performance Command Module

Handles performance analysis including drawdown and recovery metrics for market data.
"""

from typing import Dict, Optional
from tabulate import tabulate
import numpy as np

from common.base_analyzer import BaseMarketAnalyzer
from common.logging_utils import get_logger
from common.cli_utils import Period

logger = get_logger()


class MarketAnalyzer(BaseMarketAnalyzer):
    """Handles market data performance analysis."""
    
    def calculate_drawdowns(self, period: Optional[Period] = None) -> Dict[str, Dict[str, float]]:
        """Calculate drawdown and recovery for each product in the database.
        
        Args:
            period: Optional Period object to limit the analysis to
        """
        self.ensure_connection()
        
        # Get all products
        products = self.market_data.get_all_products()
        
        drawdowns = {}
        
        for product in products:
            # Get product statistics
            days = period.days if period else None
            stats = self.market_data.get_product_statistics(product, days=days)
            
            if stats:
                highest_close = stats['highest_close']
                latest_close = stats['latest_close']
                lowest_after_peak = stats.get('lowest_after_peak', latest_close)
                
                # Calculate drawdown as difference between highest and latest
                drawdown_amount = highest_close - latest_close
                drawdown_percent = (drawdown_amount / highest_close) * 100
                
                # Calculate recovery from lowest point to current price
                recovery_amount = latest_close - lowest_after_peak
                recovery_percent = (recovery_amount / lowest_after_peak) * 100 if lowest_after_peak > 0 else 0
                
                drawdowns[product] = {
                    'highest_close': highest_close,
                    'latest_close': latest_close,
                    'lowest_after_peak': lowest_after_peak,
                    'drawdown_amount': drawdown_amount,
                    'drawdown_percent': drawdown_percent,
                    'recovery_amount': recovery_amount,
                    'recovery_percent': recovery_percent
                }
        
        return drawdowns
    
    def calculate_volatilities(self, period: Optional[Period] = None, volatility_days: int = 252) -> Dict[str, Dict[str, float]]:
        """Calculate annualized volatility for each product in the database.
        
        Args:
            period: Optional Period object to limit the analysis to (for drawdown/recovery calculation)
            volatility_days: Number of days to use for volatility calculation (default: 252 = 1 year)
        
        Returns:
            Dictionary mapping product to metrics including volatility and drawdown/recovery stats
        """
        self.ensure_connection()
        
        # Get all products
        products = self.market_data.get_all_products()
        
        metrics = {}
        
        for product in products:
            # Get price history for volatility calculation (always use volatility_days)
            df = self.market_data.get_product_price_history(product, days=volatility_days)
            
            if df.empty or len(df) < 2:
                continue
            
            # Calculate daily returns
            returns = df['close'].pct_change().dropna()
            
            if len(returns) < 2:
                continue
            
            # Calculate annualized volatility (standard deviation of returns * sqrt(252))
            daily_volatility = returns.std()
            annualized_volatility = daily_volatility * np.sqrt(252)
            volatility_percent = annualized_volatility * 100  # Convert to percentage
            
            # Also get drawdown/recovery statistics for the specified period
            days = period.days if period else None
            stats = self.market_data.get_product_statistics(product, days=days)
            
            if stats:
                highest_close = stats['highest_close']
                latest_close = stats['latest_close']
                lowest_after_peak = stats.get('lowest_after_peak', latest_close)
                
                # Calculate drawdown as difference between highest and latest
                drawdown_amount = highest_close - latest_close
                drawdown_percent = (drawdown_amount / highest_close) * 100
                
                # Calculate recovery from lowest point to current price
                recovery_amount = latest_close - lowest_after_peak
                recovery_percent = (recovery_amount / lowest_after_peak) * 100 if lowest_after_peak > 0 else 0
                
                metrics[product] = {
                    'volatility_percent': volatility_percent,
                    'volatility_decimal': annualized_volatility,
                    'highest_close': highest_close,
                    'latest_close': latest_close,
                    'lowest_after_peak': lowest_after_peak,
                    'drawdown_amount': drawdown_amount,
                    'drawdown_percent': drawdown_percent,
                    'recovery_amount': recovery_amount,
                    'recovery_percent': recovery_percent
                }
        
        return metrics
    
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
        
        drawdowns = self.calculate_drawdowns(period=period)
        
        if not drawdowns:
            logger.warning("No data found for analysis")
            return
        
        # Sort by drawdown percentage (descending)
        sorted_drawdowns = sorted(drawdowns.items(), key=lambda x: x[1]['drawdown_percent'], reverse=True)
        
        # Prepare data for tabulate
        table_data = []
        for product, data in sorted_drawdowns:
            table_data.append([
                product,
                f"${data['highest_close']:.2f}",
                f"${data['latest_close']:.2f}",
                f"${data['lowest_after_peak']:.2f}",
                f"{data['drawdown_percent']:.2f}%",
                f"{data['recovery_percent']:.2f}%"
            ])
        
        # Print table using tabulate (keep using print for actual output)
        headers = ["Product", "Peak $", "Latest $", "Lowest $", "Drawdown %", "Recovery %"]
        logger.info("\n=== Performance Analysis ===")
        print(tabulate(table_data, headers=headers, tablefmt="rounded_grid"))
                
        logger.info("\n✅ Performance analysis completed!")


# CLI functionality has been moved to main.py
# This module now only exports the MarketAnalyzer class
