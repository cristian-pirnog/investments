#!/usr/bin/env python3
"""
Analyse Drawdown Command Module

Handles drawdown analysis for market data.
"""

from typing import Dict

from market_data import MarketData


class MarketAnalyzer:
    """Handles market data analysis."""
    
    def __init__(self, db_path: str):
        self.market_data = MarketData(db_path)
    
    def calculate_drawdowns(self) -> Dict[str, Dict[str, float]]:
        """Calculate drawdown for each product in the database."""
        # Get all products
        products = self.market_data.get_all_products()
        
        drawdowns = {}
        
        for product in products:
            # Get product statistics
            stats = self.market_data.get_product_statistics(product)
            
            if stats:
                highest_close = stats['highest_close']
                latest_close = stats['latest_close']
                
                # Calculate drawdown as difference between highest and latest
                drawdown_amount = highest_close - latest_close
                drawdown_percent = (drawdown_amount / highest_close) * 100
                
                drawdowns[product] = {
                    'highest_close': highest_close,
                    'latest_close': latest_close,
                    'drawdown_amount': drawdown_amount,
                    'drawdown_percent': drawdown_percent
                }
        
        return drawdowns
    
    def analyze_market_data(self):
        """Analyze market data and display drawdown information."""
        print("Analyzing market data...")
        
        self.market_data.connect_db()
        
        drawdowns = self.calculate_drawdowns()
        
        if not drawdowns:
            print("No data found for analysis")
            return
        
        print("\n=== Drawdown Analysis ===")
        print(f"{'Product':<10} {'Highest Close':<15} {'Latest Close':<15} {'Drawdown $':<15} {'Drawdown %':<15}")
        print("-" * 80)
        
        # Sort by drawdown percentage (descending)
        sorted_drawdowns = sorted(drawdowns.items(), key=lambda x: x[1]['drawdown_percent'], reverse=True)
        
        for product, data in sorted_drawdowns:
            print(f"{product:<10} ${data['highest_close']:<14.2f} ${data['latest_close']:<14.2f} "
                  f"${data['drawdown_amount']:<14.2f} {data['drawdown_percent']:<14.2f}%")
        
        # Summary statistics
        total_products = len(drawdowns)
        avg_drawdown = sum(data['drawdown_percent'] for data in drawdowns.values()) / total_products
        max_drawdown = max(data['drawdown_percent'] for data in drawdowns.values())
        min_drawdown = min(data['drawdown_percent'] for data in drawdowns.values())
        
        print("\n=== Summary ===")
        print(f"Total products analyzed: {total_products}")
        print(f"Average drawdown: {avg_drawdown:.2f}%")
        print(f"Maximum drawdown: {max_drawdown:.2f}%")
        print(f"Minimum drawdown: {min_drawdown:.2f}%")
        
        print("\n✅ Market analysis completed!")
    
    def close(self):
        """Close database connection."""
        self.market_data.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketAnalyzer class
