#!/usr/bin/env python3
"""
Market Data Module

Handles all database operations and data fetching for market analysis.
"""

import sqlite3
import polars as pl
from datetime import datetime, timedelta, date
import sys
from typing import List, Dict

from common.logging_utils import get_logger

logger = get_logger()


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
            logger.debug(f"Connected to database: {self.db_path}")
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database:\n\t\t{e}")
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
    
    def get_product_price_history(self, product: str, days: int = None) -> pl.DataFrame:
        """Get historical price data for a specific product.
        
        Args:
            product: Product symbol (e.g., 'AAPL')
            days: Optional number of days to limit the data to
            
        Returns:
            Polars DataFrame with columns: date, close, open, volume
        """
        # Build the date filter if days is specified
        date_filter = ""
        params = (product,)
        if days:
            cutoff_date = (datetime.now() - timedelta(days=days)).strftime('%Y-%m-%d')
            date_filter = f"AND date >= ?"
            params = (product, cutoff_date)
        
        query = f"""
            SELECT date, close, open, volume
            FROM market_data
            WHERE productId = ?
            {date_filter}
            ORDER BY date ASC
        """
        df = pl.read_database(query, self.conn, execute_options={"parameters": params})
        if not df.is_empty():
            df = df.with_columns([
                pl.col('date').str.to_date('%Y-%m-%d').alias('date')
            ])
        return df
    
    def get_product_statistics(self, product: str, days: int = None) -> Dict[str, float]:
        """Get statistical data for a specific product.
        
        Args:
            product: Product symbol (e.g., 'AAPL')
            days: Optional number of days to limit the analysis to
            
        Returns:
            Dictionary containing highest_close, latest_close, lowest_after_peak, and peak_date
        """
        cursor = self.conn.cursor()
        
        # Calculate the start date if days parameter is provided
        date_filter = ""
        params_base = [product]
        
        if days:
            # Get the latest date first
            cursor.execute("SELECT MAX(date) FROM market_data WHERE productId = ?", (product,))
            latest_date_result = cursor.fetchone()
            if latest_date_result and latest_date_result[0]:
                from datetime import datetime, timedelta
                latest_date = datetime.strptime(latest_date_result[0], '%Y-%m-%d')
                start_date = latest_date - timedelta(days=days)
                date_filter = " AND date >= ?"
                params_base.append(start_date.strftime('%Y-%m-%d'))
        
        # First, get the highest close and latest close
        query = f"""
            SELECT 
                MAX(close) as highest_close,
                (SELECT close 
                 FROM market_data 
                 WHERE productId = ?{date_filter}
                 ORDER BY date DESC 
                 LIMIT 1) as latest_close
            FROM market_data 
            WHERE productId = ?{date_filter}
        """
        
        params = [product] + params_base[1:] + [product] + params_base[1:]
        cursor.execute(query, params)
        
        result = cursor.fetchone()
        if not result or not result[0] or not result[1]:
            return {}
        
        highest_close = float(result[0])
        latest_close = float(result[1])
        
        # Get the date when the highest close occurred
        query = f"""
            SELECT date 
            FROM market_data 
            WHERE productId = ? AND close = ?{date_filter}
            ORDER BY date ASC
            LIMIT 1
        """
        cursor.execute(query, [product, highest_close] + params_base[1:])
        
        peak_date_result = cursor.fetchone()
        if not peak_date_result:
            return {
                'highest_close': highest_close,
                'latest_close': latest_close
            }
        
        peak_date = peak_date_result[0]
        
        # Get the lowest close after the peak date
        query = f"""
            SELECT MIN(close)
            FROM market_data 
            WHERE productId = ? AND date >= ?{date_filter}
        """
        cursor.execute(query, [product, peak_date] + params_base[1:])
        
        lowest_result = cursor.fetchone()
        lowest_after_peak = float(lowest_result[0]) if lowest_result and lowest_result[0] else latest_close
        
        return {
            'highest_close': highest_close,
            'latest_close': latest_close,
            'lowest_after_peak': lowest_after_peak,
            'peak_date': peak_date
        }
    
    def get_price_data_for_period(self, days: int) -> pl.DataFrame:
        """Get market price data for the specified number of days.
        
        Args:
            days: Number of days to retrieve data for
            
        Returns:
            Polars DataFrame with dates as index and products as columns (pivoted)
        """
        cursor = self.conn.cursor()
        
        # Get the latest date in the database
        cursor.execute("SELECT MAX(date) FROM market_data")
        latest_date = cursor.fetchone()[0]
        
        if not latest_date:
            logger.warning("No data found in database")
            return pl.DataFrame()
        
        # Calculate start date
        end_date = datetime.strptime(latest_date, '%Y-%m-%d')
        start_date = end_date - timedelta(days=days)
        
        # Get data for the specified period
        query = """
            SELECT productId, date, close 
            FROM market_data 
            WHERE date >= ? AND date <= ?
            ORDER BY productId, date
        """
        df = pl.read_database(query, self.conn, 
                             execute_options={"parameters": (start_date.strftime('%Y-%m-%d'), latest_date)})
        
        if df.is_empty():
            logger.warning(f"No data found for the last {days} days")
            return pl.DataFrame()
        
        # Convert date column
        df = df.with_columns([
            pl.col('date').str.to_date('%Y-%m-%d').alias('date')
        ])
        
        # Pivot to have products as columns
        price_data = df.pivot(index='date', columns='productId', values='close')
        
        logger.debug(f"\tRetrieved data for {price_data.width - 1} products over {len(price_data)} days")
        return price_data
    
    def get_all_products_data_polars(self, volatility_days: int = None, 
                                     period_days: int = None) -> pl.DataFrame:
        """Get price data for all products using Polars (vectorized).
        
        Args:
            volatility_days: Number of days for volatility calculation window
            period_days: Number of days for statistics calculation window
            
        Returns:
            Polars DataFrame with columns: productId, date, close, open, volume
            Data is sorted by productId and date for efficient group operations
        """
        # Determine which window to use (take the larger one to fetch all needed data)
        days_to_fetch = None
        if volatility_days is not None and period_days is not None:
            days_to_fetch = max(volatility_days, period_days)
        elif volatility_days is not None:
            days_to_fetch = volatility_days
        elif period_days is not None:
            days_to_fetch = period_days
        
        # Build query
        if days_to_fetch is not None:
            # Get latest date first
            cursor = self.conn.cursor()
            cursor.execute("SELECT MAX(date) FROM market_data")
            latest_date_result = cursor.fetchone()
            
            if not latest_date_result or not latest_date_result[0]:
                logger.warning("No data found in database")
                return pl.DataFrame()
            
            latest_date = datetime.strptime(latest_date_result[0], '%Y-%m-%d')
            start_date = latest_date - timedelta(days=days_to_fetch)
            
            query = """
                SELECT productId, date, close, open, volume
                FROM market_data
                WHERE date >= ?
                ORDER BY productId, date
            """
            params = (start_date.strftime('%Y-%m-%d'),)
        else:
            # Fetch all data
            query = """
                SELECT productId, date, close, open, volume
                FROM market_data
                ORDER BY productId, date
            """
            params = ()
        
        # Execute query and load directly into Polars
        df = pl.read_database(query, self.conn, execute_options={"parameters": params})
        
        # Convert date column to proper date type
        df = df.with_columns([
            pl.col('date').str.to_date('%Y-%m-%d').alias('date')
        ])
        
        logger.debug(f"\tFetched {len(df)} rows for {df.n_unique('productId')} products using Polars")
        return df
    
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
    
    def create_table(self):
        """Create the market_data table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS market_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            productId TEXT NOT NULL,
            date DATE NOT NULL,
            open REAL,
            close REAL,
            volume INTEGER,
            UNIQUE(productId, date)
        );
        """
        
        try:
            cursor = self.conn.cursor()
            cursor.execute(create_table_sql)
            self.conn.commit()
            logger.debug("Market data table created successfully")
        except sqlite3.Error as e:
            logger.error(f"Error creating table:\n\t\t{e}")
            sys.exit(1)
    
    def insert_market_data(self, symbol: str, data) -> int:
        """Insert market data for a symbol into the database.
        
        Args:
            symbol: Stock symbol
            data: Historical data DataFrame from yfinance (pandas or polars)
            
        Returns:
            Number of records inserted
        """
        # Convert pandas to polars if needed (yfinance returns pandas)
        if hasattr(data, 'empty'):  # pandas DataFrame
            if data.empty:
                return 0
            # Convert pandas to polars
            df = pl.from_pandas(data.reset_index())
        elif hasattr(data, 'is_empty'):  # polars DataFrame
            if data.is_empty():
                return 0
            df = data
        else:
            return 0
        
        cursor = self.conn.cursor()
        records_added = 0
        
        # Iterate through rows
        for row in df.iter_rows(named=True):
            try:
                # Handle both 'Date' (pandas index) and 'date' column names
                date_val = row.get('Date') or row.get('date')
                if hasattr(date_val, 'strftime'):
                    date_str = date_val.strftime('%Y-%m-%d')
                else:
                    date_str = str(date_val)
                
                cursor.execute("""
                    INSERT OR REPLACE INTO market_data 
                    (productId, date, open, close, volume)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    symbol,
                    date_str,
                    float(row['Open']),
                    float(row['Close']),
                    int(row['Volume'])
                ))
                records_added += 1
            except Exception as e:
                logger.error(f"Error storing data for {symbol}:\n\t\t{e}")
                continue
        
        self.conn.commit()
        logger.debug(f"\tStored {records_added} records for {symbol}")
        return records_added
    
    def get_latest_date_for_product(self, symbol: str) -> date:
        """Get the latest date for a given product in the database.
        
        Args:
            symbol: Product symbol
            
        Returns:
            Latest date as date object, or date(1900, 1, 1) if no data exists
        """
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT MAX(date) FROM market_data WHERE productId = ?
        """, (symbol,))
        result = cursor.fetchone()[0]
        # Convert string to date object
        return datetime.strptime(result if result else '1900-01-01', '%Y-%m-%d').date()
    
    def print_database_summary(self):
        """Print a comprehensive summary of the data in the database."""
        try:
            summary = self.get_database_summary()
            
            logger.info("\n=== Data Summary ===")
            logger.info(f"Total records: {summary['total_records']}")
            logger.info(f"Unique products: {summary['unique_products']}")
            
            if summary['date_range'][0] and summary['date_range'][1]:
                logger.info(f"Date range: {summary['date_range'][0]} to {summary['date_range'][1]}")
            
            logger.info("\nRecords per product:")
            for product, count in summary['records_per_product'].items():
                logger.info(f"  {product}: {count}")
                
        except sqlite3.Error as e:
            logger.error(f"Error getting data summary:\n\t\t{e}")
    
    def check_data_exists(self) -> bool:
        """Check if any data exists in the database.
        
        Returns:
            True if data exists, False otherwise
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM market_data")
        count = cursor.fetchone()[0]
        return count > 0
