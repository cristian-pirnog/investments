#!/usr/bin/env python3
"""
Database Cleanup Module

This module handles cleanup of products from the database that are no longer
in the products.txt file.
"""

from typing import List

from market_data import MarketData
from common.file_utils import read_products_from_file
from common.logging_utils import get_logger
from common.constants import CHECK_MARK_FAT, CROSS_MARK_FAT

logger = get_logger()


class DatabaseCleanup:
    def __init__(self, db_path: str = "market_data.db", products_file: str = "resources/products.txt"):
        """Initialize the DatabaseCleanup.
        
        Args:
            db_path: Path to the SQLite database file
            products_file: Path to the file containing product symbols
        """
        self.db_path = db_path
        self.products_file = products_file
        self.market_data = MarketData(db_path)
    
    def read_products(self) -> List[str]:
        """Read product symbols from file.
        
        Returns:
            List of product symbols
        """
        return read_products_from_file(self.products_file)
    
    def cleanup_database(self):
        """Remove products from database that are not in products.txt."""
        logger.info("Cleaning up database...")
        
        # Connect to database
        self.market_data.connect_db()
        
        # Read products from file
        current_products = self.read_products()
        
        if not current_products:
            logger.warning("No products found in products.txt")
            return
        
        # Get all products currently in the database
        db_products = self.market_data.get_all_products()
        
        if not db_products:
            logger.info("Database is empty, nothing to clean up")
            return
        
        # Find products to remove (in database but not in file)
        products_to_remove = [p for p in db_products if p not in current_products]
        
        if not products_to_remove:
            logger.info(f"{CHECK_MARK_FAT} No products to clean up - all database products are in products.txt")
            return
        
        logger.info(f"\n🧹 Found {len(products_to_remove)} product(s) to remove:")
        total_records = 0
        
        for product in products_to_remove:
            logger.info(f"  Removing {product}...", keep=True)
            try:
                deleted_count = self.delete_product(product)
                total_records += deleted_count
                logger.info(f"\t{CHECK_MARK_FAT} Removed ({deleted_count} records)")
            except Exception as e:
                logger.error(f"Failed to remove {product}:\n\t\t{e}")
                logger.info(f"\t{CROSS_MARK_FAT} Failed")
        
        logger.info(f"\n{CHECK_MARK_FAT} Cleanup completed! Removed {len(products_to_remove)} product(s) ({total_records} total records)")
    
    def delete_product(self, product: str) -> int:
        """Delete all data for a specific product from the database.
        
        Args:
            product: Product symbol to delete (e.g., 'AAPL')
            
        Returns:
            Number of records deleted
        """
        cursor = self.market_data.conn.cursor()
        
        # Count records before deletion
        cursor.execute("SELECT COUNT(*) FROM market_data WHERE productId = ?", (product,))
        count = cursor.fetchone()[0]
        
        # Delete the product
        cursor.execute("DELETE FROM market_data WHERE productId = ?", (product,))
        self.market_data.conn.commit()
        
        logger.debug(f"\tDeleted {count} records for {product}")
        return count
    
    def close(self):
        """Close database connection."""
        self.market_data.close()
