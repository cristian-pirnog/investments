#!/usr/bin/env python3
"""
Database Initialization Module

This module handles the initialization of the market data database,
fetching historical data from Yahoo Finance and storing it in SQLite.
"""

from typing import List

from market_data import MarketData
from common.yahoo_finance_utils import YahooFinanceClient
from common.file_utils import Product, read_products_from_file
from common.fx_utils import refresh_fx_rates
from common.logging_utils import get_logger
from common.constants import CHECK_MARK_FAT, CROSS_MARK_FAT

logger = get_logger()


class DatabaseInitializer:
    def __init__(
        self,
        market_data: MarketData,
        products_file: str = "resources/products.csv",
    ):
        """Initialize the DatabaseInitializer.

        Args:
            db_path: Path to the SQLite database file
            products_file: Path to the file containing product symbols
            verbose: If True, print detailed information during operations
        """
        self.products_file = products_file
        self.market_data = market_data
        self.yahoo_client = YahooFinanceClient()
        self.failed_products = []

    def read_products(self) -> List[Product]:
        """Read product mappings from the CSV file.

        Returns:
            Product mappings
        """
        return read_products_from_file(self.products_file)

    def fetch_historical_data(self, symbol: str, years: int = 2):
        """Fetch historical data for a given symbol.

        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            years: Number of years of historical data to fetch

        Returns:
            DataFrame with historical data (from yfinance)
        """
        return self.yahoo_client.fetch_historical_data(symbol, years)

    def initialize_database(self, years: int = 2, verbose: bool = False):
        """Initialize the database with historical data.

        Args:
            years: Number of years of historical data to fetch
        """
        logger.info(f"Initializing market data database with {years} years of data...")

        # Create table
        self.market_data.create_table()

        # Read products
        products = self.read_products()

        if not products:
            raise ValueError("Products CSV is empty")

        self.market_data.sync_products(products)

        # Fetch and store data for each product
        for i, product in enumerate(products, 1):
            symbol = product.yahoo_id
            # In non-verbose mode, use info level for one-line status
            logger.info(f"Processing {i}/{len(products)}: {symbol}...", keep=True)

            try:
                # Fetch historical data
                historical_data = self.fetch_historical_data(symbol, years)

                # Check if data was fetched successfully
                if historical_data.empty:
                    self.failed_products.append(symbol)
                    logger.info(f"\t{CROSS_MARK_FAT} Failed")
                    continue

                # Store in database using MarketData
                records_added = self.market_data.insert_market_data(
                    symbol, historical_data
                )

                if records_added > 0:
                    logger.info(f"\t{CHECK_MARK_FAT} Succeeded")
                else:
                    self.failed_products.append(symbol)
                    logger.info(f"\t{CROSS_MARK_FAT} Failed")

            except Exception as e:
                self.failed_products.append(symbol)
                logger.debug(f"Error processing {symbol}:\n\t\t{e}")
                logger.info(f"\t{CROSS_MARK_FAT} Failed")

        refresh_fx_rates(self.market_data, self.yahoo_client)

        # Show summary
        if verbose:
            self.market_data.print_database_summary()

        # Print failed products if any
        if self.failed_products:
            logger.warning(
                f"\n⚠️  Failed to initialize {len(self.failed_products)} product(s):"
            )
            for product in self.failed_products:
                logger.warning(f"  - {product}")
            raise RuntimeError(
                f"Failed to initialize {len(self.failed_products)} product(s)"
            )

        logger.info(f"\n{CHECK_MARK_FAT} Database initialization completed!")

    def close(self):
        """Close the Yahoo Finance session; the caller owns the database."""
        self.yahoo_client.close()
