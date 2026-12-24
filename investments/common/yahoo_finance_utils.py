#!/usr/bin/env python3
"""
Yahoo Finance Utilities

Common functionality for fetching data from Yahoo Finance.
"""

import yfinance as yf
from datetime import datetime, timedelta
from typing import Optional
from dataclasses import dataclass
from curl_cffi import requests

from .logging_utils import get_logger

logger = get_logger()


class YahooFinanceClient:
    """Unified client for Yahoo Finance data fetching."""
    
    def __init__(self):
        """Initialize the Yahoo Finance client with a reusable session.
        
        Args:
            verbose: If True, print detailed information during operations
        """
        self.session = Session(impersonate="chrome")
    
    def fetch_historical_data(self, symbol: str, years: int = 2):
        """
        Fetch historical data for a given symbol from yfinance.
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            years: Number of years of historical data to fetch
            
        Returns:
            pandas DataFrame with historical data (from yfinance)
        """

        ticker = yf.Ticker(symbol, session=self.session)
        # Yahoo's end boundary is exclusive. Ending at today keeps the latest
        # possible row at yesterday, including when this runs during market hours.
        hist = ticker.history(period=f"{years}y", end=datetime.now().date(), interval="1d")
        logger.debug(f"\tFetched {len(hist)} records for {symbol} ({years} years)")
        return hist
    
    def fetch_recent_data(self, symbol: str, start_date: str, 
                         end_date: Optional[datetime] = None):
        """
        Fetch recent data for a symbol since the given date from yfinance.
        
        Args:
            symbol: Stock symbol (e.g., 'AAPL')
            start_date: Start date in 'YYYY-MM-DD' format
            end_date: End date, defaults to current date
            
        Returns:
            pandas DataFrame with recent data (from yfinance)
        """

        ticker = yf.Ticker(symbol, session=self.session)
        start_datetime = datetime.strptime(start_date, '%Y-%m-%d') + timedelta(days=1)
        # Daily bars only, with an exclusive end of today by default so Yahoo
        # cannot return a partial current-day bar.
        end_datetime = end_date or datetime.now().date()
        hist = ticker.history(
            start=start_datetime, end=end_datetime, interval="1d"
        )
        logger.debug(f"\tFetched {len(hist)} new records for {symbol}")
        return hist

    def fetch_fx_rates(self, currency: str, start_date: str, end_date: str):
        """Return daily CHF per unit of currency; Yahoo uses CHF=X for USD/CHF."""
        symbol = "CHF=X" if currency == "USD" else f"{currency}CHF=X"
        history = yf.Ticker(symbol, session=self.session).history(
            start=start_date, end=end_date, interval="1d", raise_errors=True
        )
        logger.debug(f"\tFetched {len(history)} {currency}/CHF rates from {symbol}")
        return history
    
    def close(self):
        """Close the session (cleanup method)."""
        if hasattr(self.session, 'close'):
            self.session.close()


# The code below is a workaround for the mismatch between yfinance and curl-cffi
# when retrieving cookies. In the file yfinance/data.py the cookies are expected to
# be convertible to a list of objects (via the list() function) with fields 'name'
# and 'value', while the Cookies object returned by curl-cffi's Session::get() method,
# when converted to list only has 'str' elements.
# The wrapper class below makes the appropriate conversion.
class Session(requests.Session):
    def __init__(self, curl = None, thread = None, use_thread_local_curl = True, **kwargs):
        super().__init__(curl, thread, use_thread_local_curl, **kwargs)

    def get(self, *args, **kwargs):
        response = super().get(*args, **kwargs)
        response.cookies = [Cookie(k, v) for k, v in dict(response.cookies).items()]
        return response

@dataclass
class Cookie():
    name: str
    value: str
