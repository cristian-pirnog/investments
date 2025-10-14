#!/usr/bin/env python3
"""
Update Command Module

Handles updating market data with the latest values from Yahoo Finance.
"""

import pandas as pd
from datetime import datetime
from typing import List

from init_db import DatabaseInitializer
from market_data import MarketData
from common.yahoo_finance_utils import YahooFinanceClient
from common.file_utils import read_products_from_file


class MarketUpdater:
    """Handles updating market data with latest values."""
    
    def __init__(self, db_path: str, products_file: str):
        self.db_path = db_path
        self.products_file = products_file
        self.market_data = MarketData(db_path)
        self.yahoo_client = YahooFinanceClient()
    
    def get_products_from_file(self) -> List[str]:
        """Read product symbols from file."""
        try:
            return read_products_from_file(self.products_file)
        except (FileNotFoundError, IOError) as e:
            print(f"Error: {e}")
            return []
    
    
    def fetch_recent_data(self, symbol: str, start_date: str) -> pd.DataFrame:
        """Fetch recent data for a symbol since the given date."""
        return self.yahoo_client.fetch_recent_data(symbol, start_date)
    
    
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
        """Close database connection and yahoo client."""
        self.market_data.close()
        self.yahoo_client.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketUpdater class
