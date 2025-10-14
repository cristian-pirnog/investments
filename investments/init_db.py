#!/usr/bin/env python3
"""
Database Initialization Module

This module handles the initialization of the market data database,
fetching historical data from Yahoo Finance and storing it in SQLite.
"""

import pandas as pd
from datetime import datetime
from typing import List

from market_data import MarketData
from common.yahoo_finance_utils import YahooFinanceClient
from common.file_utils import read_products_from_file


class DatabaseInitializer:
    def __init__(self, db_path: str = "market_data.db", products_file: str = "resources/products.txt"):
        """Initialize the DatabaseInitializer.
        
        Args:
            db_path: Path to the SQLite database file
            products_file: Path to the file containing product symbols
        """
        self.db_path = db_path
        self.products_file = products_file
        self.market_data = MarketData(db_path)
        self.yahoo_client = YahooFinanceClient()
    
    def read_products(self) -> List[str]:
        """Read product symbols from file.
        
        Returns:
            List of product symbols
        """
        return read_products_from_file(self.products_file)
    
    def fetch_historical_data(self, symbol: str, years: int = 2) -> pd.DataFrame:
        """Fetch historical data for a given symbol.
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            years: Number of years of historical data to fetch
            
        Returns:
            DataFrame with historical data
        """
        return self.yahoo_client.fetch_historical_data(symbol, years)
    
    
    def initialize_database(self, years: int = 2):
        """Initialize the database with historical data.
        
        Args:
            years: Number of years of historical data to fetch
        """
        print(f"Initializing market data database with {years} years of data...")
        
        # Connect to database
        self.market_data.connect_db()
        
        # Create table
        self.market_data.create_table()
        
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
            
            # Store in database using MarketData
            self.market_data.insert_market_data(symbol, historical_data)
        
        # Show summary
        self.market_data.print_database_summary()
        
        print("\n✅ Database initialization completed!")
    
    def close(self):
        """Close database connection and yahoo client."""
        self.market_data.close()
        self.yahoo_client.close()
