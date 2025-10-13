#!/usr/bin/env python3
"""
Market Data Module

Handles all database operations and data fetching for market analysis.
"""

import sqlite3
import pandas as pd
from datetime import datetime, timedelta
import sys
from typing import List, Dict, Tuple


class MarketData:
    """Handles market data database operations and queries."""
    
    def __init__(self, db_path: str):
        """Initialize MarketData with database path.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        self.conn = None
    
    def connect_db(self):
        """Connect to the SQLite database."""
        try:
            self.conn = sqlite3.connect(self.db_path)
            print(f"Connected to database: {self.db_path}")
        except sqlite3.Error as e:
            print(f"Error connecting to database: {e}")
            sys.exit(1)
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
    
    def get_all_products(self) -> List[str]:
        """Get list of all products in the database.
        
        Returns:
            List of product symbols
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT DISTINCT productId FROM market_data")
        return [row[0] for row in cursor.fetchall()]
    
    def get_product_statistics(self, product: str) -> Dict[str, float]:
        """Get statistical data for a specific product.
        
        Args:
            product: Product symbol (e.g., 'AAPL')
            
        Returns:
            Dictionary containing highest_close and latest_close prices
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT 
                MAX(closeBidPrice) as highest_close,
                (SELECT closeBidPrice 
                 FROM market_data 
                 WHERE productId = ? 
                 ORDER BY date DESC 
                 LIMIT 1) as latest_close
            FROM market_data 
            WHERE productId = ?
        """, (product, product))
        
        result = cursor.fetchone()
        if result and result[0] and result[1]:
            return {
                'highest_close': float(result[0]),
                'latest_close': float(result[1])
            }
        return {}
    
    def get_price_data_for_period(self, days: int = 252) -> pd.DataFrame:
        """Get market price data for the specified number of days.
        
        Args:
            days: Number of days to retrieve data for
            
        Returns:
            DataFrame with dates as index and products as columns
        """
        cursor = self.conn.cursor()
        
        # Get the latest date in the database
        cursor.execute("SELECT MAX(date) FROM market_data")
        latest_date = cursor.fetchone()[0]
        
        if not latest_date:
            print("No data found in database")
            return pd.DataFrame()
        
        # Calculate start date
        end_date = datetime.strptime(latest_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=days)
        
        # Get data for the specified period
        cursor.execute("""
            SELECT productId, date, closeBidPrice 
            FROM market_data 
            WHERE date >= ? AND date <= ?
            ORDER BY productId, date
        """, (start_date.strftime('%Y-%m-%d'), latest_date))
        
        data = cursor.fetchall()
        if not data:
            print(f"No data found for the last {days} days")
            return pd.DataFrame()
        
        # Convert to DataFrame and pivot
        df = pd.DataFrame(data, columns=['productId', 'date', 'closeBidPrice'])
        df['date'] = pd.to_datetime(df['date'])
        
        # Pivot to have products as columns
        price_data = df.pivot(index='date', columns='productId', values='closeBidPrice')
        
        print(f"Retrieved data for {len(price_data.columns)} products over {len(price_data)} days")
        return price_data
    
    def get_database_summary(self) -> Dict[str, any]:
        """Get summary statistics of the database.
        
        Returns:
            Dictionary containing database summary information
        """
        cursor = self.conn.cursor()
        
        # Get total records
        cursor.execute("SELECT COUNT(*) FROM market_data")
        total_records = cursor.fetchone()[0]
        
        # Get unique products
        cursor.execute("SELECT COUNT(DISTINCT productId) FROM market_data")
        unique_products = cursor.fetchone()[0]
        
        # Get date range
        cursor.execute("SELECT MIN(date), MAX(date) FROM market_data")
        min_date, max_date = cursor.fetchone()
        
        # Get records per product
        cursor.execute("""
            SELECT productId, COUNT(*) as record_count 
            FROM market_data 
            GROUP BY productId 
            ORDER BY record_count DESC
        """)
        records_per_product = dict(cursor.fetchall())
        
        return {
            'total_records': total_records,
            'unique_products': unique_products,
            'date_range': (min_date, max_date),
            'records_per_product': records_per_product
        }
    
    def check_data_exists(self) -> bool:
        """Check if any data exists in the database.
        
        Returns:
            True if data exists, False otherwise
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM market_data")
        count = cursor.fetchone()[0]
        return count > 0
