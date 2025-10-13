#!/usr/bin/env python3
"""
Update Command Module

Handles updating market data with the latest values from Yahoo Finance.
"""

import sqlite3
import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import os
import sys
from typing import List

from init_db import DatabaseInitializer


class MarketUpdater:
    """Handles updating market data with latest values."""
    
    def __init__(self, db_path: str = "resources/market_data.db", products_file: str = "resources/products.txt"):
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
    
    def get_existing_products(self) -> List[str]:
        """Get list of products already in the database."""
        cursor = self.conn.cursor()
        cursor.execute("SELECT DISTINCT productId FROM market_data")
        return [row[0] for row in cursor.fetchall()]
    
    def get_products_from_file(self) -> List[str]:
        """Read product symbols from file."""
        if not os.path.exists(self.products_file):
            print(f"Products file not found: {self.products_file}")
            return []
        
        try:
            with open(self.products_file, 'r') as f:
                products = [line.strip() for line in f if line.strip()]
            return products
        except IOError as e:
            print(f"Error reading products file: {e}")
            return []
    
    def get_latest_date_for_product(self, symbol: str) -> str:
        """Get the latest date for a given product in the database."""
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT MAX(date) FROM market_data WHERE productId = ?
        """, (symbol,))
        result = cursor.fetchone()[0]
        return result if result else "1900-01-01"
    
    def fetch_recent_data(self, symbol: str, start_date: str) -> pd.DataFrame:
        """Fetch recent data for a symbol since the given date."""
        try:
            ticker = yf.Ticker(symbol)
            # Add one day to start_date to avoid duplicates
            start_datetime = datetime.strptime(start_date, '%Y-%m-%d') + timedelta(days=1)
            end_datetime = datetime.now()
            
            hist = ticker.history(start=start_datetime, end=end_datetime)
            
            if hist.empty:
                print(f"No new data found for symbol: {symbol}")
                return pd.DataFrame()
            
            print(f"Fetched {len(hist)} new records for {symbol}")
            return hist
        except Exception as e:
            print(f"Error fetching data for {symbol}: {e}")
            return pd.DataFrame()
    
    def store_data(self, symbol: str, data: pd.DataFrame):
        """Store new data in the database."""
        if data.empty:
            return
        
        cursor = self.conn.cursor()
        records_added = 0
        
        for date, row in data.iterrows():
            try:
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
                records_added += 1
            except Exception as e:
                print(f"Error storing data for {symbol} on {date}: {e}")
                continue
        
        self.conn.commit()
        print(f"Added {records_added} new records for {symbol}")
    
    def update_market_data(self):
        """Update market data for all products."""
        print("Updating market data...")
        
        self.connect_db()
        
        # Get existing products and products from file
        existing_products = set(self.get_existing_products())
        file_products = set(self.get_products_from_file())
        
        # Products to update (existing ones)
        products_to_update = existing_products.intersection(file_products)
        
        # New products to add (in file but not in database)
        new_products = file_products - existing_products
        
        print(f"Found {len(products_to_update)} existing products to update")
        print(f"Found {len(new_products)} new products to add")
        
        # Update existing products
        for symbol in products_to_update:
            print(f"\nUpdating {symbol}...")
            latest_date = self.get_latest_date_for_product(symbol)
            recent_data = self.fetch_recent_data(symbol, latest_date)
            self.store_data(symbol, recent_data)
        
        # Add new products with full historical data
        if new_products:
            print("\nAdding historical data for new products...")
            initializer = DatabaseInitializer(self.db_path, self.products_file)
            initializer.conn = self.conn  # Reuse existing connection
            
            for symbol in new_products:
                print(f"\nAdding historical data for {symbol}...")
                historical_data = initializer.fetch_historical_data(symbol)
                initializer.process_and_store_data(symbol, historical_data)
        
        print("\n✅ Market data update completed!")
    
    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketUpdater class
