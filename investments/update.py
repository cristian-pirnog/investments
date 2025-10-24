#!/usr/bin/env python3
"""
Update Command Module

Handles updating market data with the latest values from Yahoo Finance.
"""

from typing import List
from datetime import datetime, timedelta

from init_db import DatabaseInitializer
from market_data import MarketData
from common.yahoo_finance_utils import YahooFinanceClient
from common.file_utils import read_products_from_file
from common.logging_utils import get_logger
from common.constants import CHECK_MARK_FAT, CROSS_MARK_FAT

logger = get_logger()


class MarketUpdater:
    """Handles updating market data with latest values."""
    
    def __init__(self, db_path: str, products_file: str):
        self.db_path = db_path
        self.products_file = products_file
        self.market_data = MarketData(db_path)
        self.yahoo_client = YahooFinanceClient()
        self.failed_products = []
    
    def get_products_from_file(self) -> List[str]:
        """Read product symbols from file."""
        try:
            return read_products_from_file(self.products_file)
        except (FileNotFoundError, IOError) as e:
            logger.error(f"Error:\n\t\t{e}")
            return []
    
    
    def fetch_recent_data(self, symbol: str, start_date: str):
        """Fetch recent data for a symbol since the given date (from yfinance)."""
        return self.yahoo_client.fetch_recent_data(symbol, start_date)
    
    
    def update_market_data(self):
        """Update market data for all products."""
        logger.info("Updating market data\n")
        
        # Connect to database
        self.market_data.connect_db()
        
        # Get existing products and products from file
        existing_products = set(self.market_data.get_all_products())
        file_products = set(self.get_products_from_file())
        
        # Products to update (existing ones)
        products_to_update = existing_products.intersection(file_products)
        
        # New products to add (in file but not in database)
        new_products = file_products - existing_products
        
        logger.info(f"Found {len(products_to_update)} existing products to update")
        logger.info(f"Found {len(new_products)} new products to add\n")
        
        # Update existing products
        total_existing = len(products_to_update)
        for i, symbol in enumerate(sorted(products_to_update), 1):
            logger.info(f"Processing {i}/{total_existing}: {symbol}...", keep=True)
            
            try:
                latest_date = self.market_data.get_latest_date_for_product(symbol)
                
                # Check if the next fetch date would be in the future
                # fetch_recent_data adds 1 day to avoid duplicates
                next_date = latest_date + timedelta(days=1)
                if next_date >= datetime.now().date():
                    logger.debug(f"Data is current for {symbol}")
                    logger.info(f"\t{CHECK_MARK_FAT} Succeeded (already up to date)")
                    continue
                
                # Convert date to string for Yahoo Finance API
                recent_data = self.fetch_recent_data(symbol, latest_date.strftime('%Y-%m-%d'))
                
                if recent_data.empty:
                    logger.debug(f"No updates needed for {symbol}")
                    logger.info(f"\t{CHECK_MARK_FAT} Succeeded (no new data)")
                    continue
                
                records_added = self.market_data.insert_market_data(symbol, recent_data)
                
                if records_added > 0:
                    logger.info(f"\t{CHECK_MARK_FAT} Succeeded")
                else:
                    self.failed_products.append(symbol)
                    logger.info(f"\t{CROSS_MARK_FAT} Failed")
                        
            except Exception as e:
                self.failed_products.append(symbol)
                logger.info(f"\t{CROSS_MARK_FAT} Failed")
                logger.debug(f"Error updating {symbol}:\n\t\t{e}")
        
        # Add new products with full historical data
        if new_products:
            logger.info(f"\nAdding historical data for {len(new_products)} new products...")
            initializer = DatabaseInitializer(self.db_path, self.products_file)
            initializer.market_data = self.market_data  # Reuse existing MarketData instance
            initializer.yahoo_client = self.yahoo_client  # Reuse existing client
            
            total_new = len(new_products)
            for i, symbol in enumerate(sorted(new_products), 1):
                logger.info(f"Processing {i}/{total_new}: {symbol}...", keep=True)
                
                try:
                    historical_data = initializer.fetch_historical_data(symbol)
                    
                    if historical_data.empty:
                        self.failed_products.append(symbol)
                        logger.info(f"\t{CROSS_MARK_FAT} Failed")
                        continue
                    
                    records_added = self.market_data.insert_market_data(symbol, historical_data)
                    
                    if records_added > 0:
                        logger.info(f"\t{CHECK_MARK_FAT} Succeeded")
                    else:
                        self.failed_products.append(symbol)
                        logger.info(f"\t{CROSS_MARK_FAT} Failed")
                            
                except Exception as e:
                    self.failed_products.append(symbol)
                    logger.info(f"\t{CROSS_MARK_FAT} Failed")
                    logger.debug(f"Error adding {symbol}:\n\t\t{e}")
        
        # Print failed products if any
        if self.failed_products:
            logger.warning(f"\n⚠️  Failed to update {len(self.failed_products)} product(s):")
            for product in self.failed_products:
                logger.warning(f"  - {product}")
        
        logger.info(f"\n{CHECK_MARK_FAT} Market data update completed!")
    
    def close(self):
        """Close database connection and yahoo client."""
        self.market_data.close()
        self.yahoo_client.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketUpdater class
