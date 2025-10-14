#!/usr/bin/env python3
"""
Base Analyzer Class

Provides common functionality for market data analyzers.
"""

from abc import ABC, abstractmethod
from market_data import MarketData


class BaseMarketAnalyzer(ABC):
    """
    Base class for market data analyzers.
    
    Provides common database connection management and shared functionality.
    """
    
    def __init__(self, db_path: str):
        """
        Initialize the analyzer with database path.
        
        Args:
            db_path: Path to the SQLite database file
        """
        self.db_path = db_path
        self.market_data = MarketData(db_path)
    
    def __enter__(self):
        """Context manager entry - connect to database."""
        self.market_data.connect_db()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit - close database connection."""
        self.close()
    
    def close(self):
        """Close database connection."""
        if self.market_data:
            self.market_data.close()
    
    @abstractmethod
    def analyze(self, *args, **kwargs):
        """
        Abstract method for analysis implementation.
        
        Subclasses must implement their specific analysis logic.
        """
        pass
    
    def ensure_connection(self):
        """Ensure database connection is established."""
        if not self.market_data.conn:
            self.market_data.connect_db()
