#!/usr/bin/env python3
"""
Database Initialization Module

This module handles the initialization of the market data database,
fetching historical data from Yahoo Finance and storing it in SQLite.
"""

import sqlite3
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import os
import sys
from typing import List


class DatabaseInitializer:
    def __init__(self, db_path: str = "market_data.db", products_file: str = "resources/products.txt"):
        """Initialize the DatabaseInitializer.
        
        Args:
            db_path: Path to the SQLite database file
            products_file: Path to the file containing product symbols
        """
        self.db_path = db_path
        self.products_file = products_file
        self.conn = None
        
    def connect_db(self):
        """Connect to the SQLite database."""
        try:
            self.conn = sqlite3.connect(self.db_path)
            print(f"Connected to database: {self.db_path}")
        except sqlite3.Error as e:
            print(f"Error connecting to database: {e}")
            sys.exit(1)
    
    def create_table(self):
        """Create the market_data table if it doesn't exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS market_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            productId TEXT NOT NULL,
            date TEXT NOT NULL,
            openBidPrice REAL,
            openAskPrice REAL,
            closeBidPrice REAL,
            closeAskPrice REAL,
            volume INTEGER,
            UNIQUE(productId, date)
        );
        """
        
        try:
            cursor = self.conn.cursor()
            cursor.execute(create_table_sql)
            self.conn.commit()
            print("Market data table created successfully")
        except sqlite3.Error as e:
            print(f"Error creating table: {e}")
            sys.exit(1)
    
    def read_products(self) -> List[str]:
        """Read product symbols from file.
        
        Returns:
            List of product symbols
        """
        if not os.path.exists(self.products_file):
            print(f"Products file not found: {self.products_file}")
            sys.exit(1)
        
        try:
            with open(self.products_file, 'r') as f:
                products = [line.strip() for line in f if line.strip()]
            print(f"Read {len(products)} products from {self.products_file}")
            return products
        except IOError as e:
            print(f"Error reading products file: {e}")
            sys.exit(1)
    
    def fetch_historical_data(self, symbol: str, years: int = 2) -> pd.DataFrame:
        """Fetch historical data for a given symbol.
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            years: Number of years of historical data to fetch
            
        Returns:
            DataFrame with historical data
        """
        try:
            ticker = yf.Ticker(symbol)
            period = f"{years}y"
            hist = ticker.history(period=period)
            
            if hist.empty:
                print(f"No data found for symbol: {symbol}")
                return pd.DataFrame()
            
            print(f"Fetched {len(hist)} records for {symbol} ({years} years)")
            return hist
        except Exception as e:
            print(f"Error fetching data for {symbol}: {e}")
            return pd.DataFrame()
    
    def process_and_store_data(self, symbol: str, data: pd.DataFrame):
        """Process historical data and store it in the database.
        
        Args:
            symbol: Stock symbol
            data: Historical data DataFrame from yfinance
        """
        if data.empty:
            return
        
        cursor = self.conn.cursor()
        
        for date, row in data.iterrows():
            try:
                # Note: Yahoo Finance provides OHLC data, not bid/ask prices
                # We'll use Open as both bid and ask prices for open
                # and Close as both bid and ask prices for close
                # This is a reasonable approximation for historical data
                
                cursor.execute("""
                    INSERT OR REPLACE INTO market_data 
                    (productId, date, openBidPrice, openAskPrice, closeBidPrice, closeAskPrice, volume)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    symbol,
                    date.strftime('%Y-%m-%d'),
                    float(row['Open']),      # openBidPrice
                    float(row['Open']),      # openAskPrice
                    float(row['Close']),     # closeBidPrice
                    float(row['Close']),     # closeAskPrice
                    int(row['Volume'])       # volume
                ))
            except Exception as e:
                print(f"Error storing data for {symbol} on {date}: {e}")
                continue
        
        self.conn.commit()
        print(f"Stored {len(data)} records for {symbol}")
    
    def get_data_summary(self):
        """Print a summary of the data in the database."""
        try:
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
            
            print("\n=== Data Summary ===")
            print(f"Total records: {total_records}")
            print(f"Unique products: {unique_products}")
            print(f"Date range: {min_date} to {max_date}")
            
            # Show records per product
            cursor.execute("""
                SELECT productId, COUNT(*) as record_count 
                FROM market_data 
                GROUP BY productId 
                ORDER BY record_count DESC
            """)
            
            print("\nRecords per product:")
            for product, count in cursor.fetchall():
                print(f"  {product}: {count}")
                
        except sqlite3.Error as e:
            print(f"Error getting data summary: {e}")
    
    def initialize_database(self, years: int = 2):
        """Initialize the database with historical data.
        
        Args:
            years: Number of years of historical data to fetch
        """
        print(f"Initializing market data database with {years} years of data...")
        
        # Connect to database
        self.connect_db()
        
        # Create table
        self.create_table()
        
        # Read products
        products = self.read_products()
        
        if not products:
            print("No products found to process")
            return
        
        # Fetch and store data for each product
        for i, symbol in enumerate(products, 1):
            print(f"\nProcessing {i}/{len(products)}: {symbol}")
            
            # Fetch historical data
            historical_data = self.fetch_historical_data(symbol, years)
            
            # Store in database
            self.process_and_store_data(symbol, historical_data)
        
        # Show summary
        self.get_data_summary()
        
        print("\n✅ Database initialization completed!")
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            print("Database connection closed")
