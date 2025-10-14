#!/usr/bin/env python3
"""
Update Command Module

Handles updating market data with the latest values from Yahoo Finance.
"""

import yfinance as yf
import pandas as pd
from datetime import datetime, timedelta
import os
from typing import List
from curl_cffi import requests

from init_db import DatabaseInitializer
from market_data import MarketData


class MarketUpdater:
    """Handles updating market data with latest values."""
    
    def __init__(self, db_path: str, products_file: str):
        self.db_path = db_path
        self.products_file = products_file
        self.market_data = MarketData(db_path)
    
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
    
    
    def fetch_recent_data(self, symbol: str, start_date: str) -> pd.DataFrame:
        """Fetch recent data for a symbol since the given date."""
        try:
            session = requests.Session(impersonate="chrome")
            ticker = yf.Ticker(symbol, session=session)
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
    
    
    def update_market_data(self):
        """Update market data for all products."""
        print("Updating market data...")
        
        # Connect to database
        self.market_data.connect_db()
        
        # Get existing products and products from file
        existing_products = set(self.market_data.get_all_products())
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
            latest_date = self.market_data.get_latest_date_for_product(symbol)
            recent_data = self.fetch_recent_data(symbol, latest_date)
            self.market_data.insert_market_data(symbol, recent_data)
        
        # Add new products with full historical data
        if new_products:
            print("\nAdding historical data for new products...")
            initializer = DatabaseInitializer(self.db_path, self.products_file)
            initializer.market_data = self.market_data  # Reuse existing MarketData instance
            
            for symbol in new_products:
                print(f"\nAdding historical data for {symbol}...")
                historical_data = initializer.fetch_historical_data(symbol)
                self.market_data.insert_market_data(symbol, historical_data)
        
        print("\n✅ Market data update completed!")
    
    def close(self):
        """Close database connection."""
        self.market_data.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketUpdater class
