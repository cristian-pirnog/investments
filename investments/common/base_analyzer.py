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

    def __init__(self, market_data: MarketData):
        """
        Initialize the analyzer with database path.

        Args:
            db_path: Path to the SQLite database file
        """
        self.market_data = market_data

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
            self.market_data._connect_db()
