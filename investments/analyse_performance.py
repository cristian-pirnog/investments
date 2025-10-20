#!/usr/bin/env python3
"""
Analyse Performance Command Module

Handles performance analysis including drawdown and recovery metrics for market data.
"""

from typing import Dict
from tabulate import tabulate

from common.base_analyzer import BaseMarketAnalyzer
from common.logging_utils import get_logger

logger = get_logger()


class MarketAnalyzer(BaseMarketAnalyzer):
    """Handles market data performance analysis."""
    
    def calculate_drawdowns(self, years: int = None) -> Dict[str, Dict[str, float]]:
        """Calculate drawdown and recovery for each product in the database.
        
        Args:
            years: Optional number of years to limit the analysis to
        """
        self.ensure_connection()
        
        # Get all products
        products = self.market_data.get_all_products()
        
        drawdowns = {}
        
        # Convert years to days if specified
        days = years * 365 if years else None
        
        for product in products:
            # Get product statistics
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
    
    def analyze(self):
        """Implementation of abstract analyze method."""
        return self.analyze_market_data()
    
    def analyze_market_data(self, years: int = None):
        """Analyze market data and display performance information.
        
        Args:
            years: Optional number of years to limit the analysis to
        """
        if years:
            logger.info(f"Analyzing market performance (last {years} year{'s' if years > 1 else ''})...")
        else:
            logger.info("Analyzing market performance (all historical data)...")
        
        drawdowns = self.calculate_drawdowns(years=years)
        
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
        
        # Summary statistics
        total_products = len(drawdowns)
        avg_drawdown = sum(data['drawdown_percent'] for data in drawdowns.values()) / total_products
        max_drawdown = max(data['drawdown_percent'] for data in drawdowns.values())
        min_drawdown = min(data['drawdown_percent'] for data in drawdowns.values())
        avg_recovery = sum(data['recovery_percent'] for data in drawdowns.values()) / total_products
        
        logger.info("\n=== Summary ===")
        logger.info(f"Total products analyzed: {total_products}")
        logger.info(f"Average drawdown: {avg_drawdown:.2f}%")
        logger.info(f"Maximum drawdown: {max_drawdown:.2f}%")
        logger.info(f"Minimum drawdown: {min_drawdown:.2f}%")
        logger.info(f"Average recovery: {avg_recovery:.2f}%")
        
        logger.info("\n✅ Performance analysis completed!")


# CLI functionality has been moved to main.py
# This module now only exports the MarketAnalyzer class
