#!/usr/bin/env python3
"""
Market Data Module

Handles all database operations and data fetching for market analysis.
"""

import sqlite3
import math
from bisect import bisect_right
import polars as pl
from datetime import datetime, timedelta, date
import sys
from typing import List, Dict
from common.file_utils import Product

from loguru import logger


class MarketData:
    """Handles market data database operations and queries."""

    def __init__(self, db_path: str):
        """Initialize MarketData with database path.

        Args:
            db_path: Path to the SQLite database file
        """
        logger.debug(f"Initializing MarketData with database: {db_path}")
        self.conn = self._connect_db(db_path)

    @staticmethod
    def _connect_db(db_path):
        """Connect to the SQLite database."""
        try:
            connection = sqlite3.connect(db_path)
            logger.debug(f"Connected to database: {db_path}")
            return connection
        except sqlite3.Error as e:
            logger.error(f"Error connecting to database:\n\t\t{e}")
            sys.exit(1)

    def close(self):
        """Close database connection."""
        if self.conn:
            self.conn.close()
            self.conn = None

    def get_all_products(self) -> List[str]:
        """Get list of all products in the database.

        Returns:
            List of product symbols
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT DISTINCT productId FROM market_data")
        return [row[0] for row in cursor.fetchall()]

    def sync_products(self, products: List[Product]):
        """Persist the CSV mapping without changing existing raw price rows."""
        with self.conn:
            self.conn.executemany(
                """INSERT INTO products (productId, ibkr, currency) VALUES (?, ?, ?)
                   ON CONFLICT(productId) DO UPDATE SET
                       ibkr = excluded.ibkr, currency = excluded.currency""",
                [(p.yahoo_id, p.ibkr, p.currency) for p in products],
            )

    def get_fx_requirements(self):
        """Return currency and asset date range needing CHF conversion."""
        return self.conn.execute(
            """SELECT p.currency, MIN(m.date), MAX(m.date)
               FROM market_data m JOIN products p ON p.productId = m.productId
               WHERE p.currency != 'CHF'
               GROUP BY p.currency"""
        ).fetchall()

    def require_currency_for_all_products(self):
        """Reject legacy price rows that have no CSV currency mapping."""
        missing = [row[0] for row in self.conn.execute(
            """SELECT DISTINCT m.productId FROM market_data m
               LEFT JOIN products p ON p.productId = m.productId
               WHERE p.productId IS NULL ORDER BY m.productId"""
        )]
        if missing:
            raise RuntimeError(
                "Currency missing for " + ", ".join(missing)
                + "; add them to products.csv or run cleanup, then update"
            )

    def insert_fx_rates(self, currency: str, data) -> int:
        """Store CHF per one unit of source currency for each FX trading day."""
        records = []
        for index, (fx_date, row) in enumerate(data.iterrows(), 1):
            try:
                rate = float(row["Close"])
                if not math.isfinite(rate) or rate <= 0:
                    raise ValueError("FX rate must be positive and finite")
                records.append((currency, fx_date.date().isoformat(), rate))
            except (AttributeError, KeyError, TypeError, ValueError) as error:
                raise ValueError(
                    f"Invalid {currency}/CHF FX rate at row {index}: {error}"
                ) from error
        with self.conn:
            self.conn.executemany(
                """INSERT OR REPLACE INTO fx_rates (currency, date, chf_per_unit)
                   VALUES (?, ?, ?)""",
                records,
            )
        return len(records)

    def _convert_prices_to_chf(self, df: pl.DataFrame) -> pl.DataFrame:
        """Apply the same-day or latest earlier FX close to every raw price."""
        if df.is_empty():
            return df
        try:
            currencies = dict(self.conn.execute("SELECT productId, currency FROM products"))
            fx_rows = self.conn.execute(
                "SELECT currency, date, chf_per_unit FROM fx_rates ORDER BY currency, date"
            ).fetchall()
        except sqlite3.OperationalError as error:
            raise RuntimeError(
                "Currency data is missing; run init or update with products.csv"
            ) from error
        rates = {}
        for currency, fx_date, rate in fx_rows:
            dates, values = rates.setdefault(currency, ([], []))
            dates.append(fx_date)
            values.append(rate)

        factors = []
        for product, price_date in df.select("productId", "date").iter_rows():
            currency = currencies.get(product)
            if currency is None:
                raise RuntimeError(
                    f"Currency missing for {product}; run init or update with products.csv"
                )
            if currency == "CHF":
                factors.append(1.0)
                continue
            fx_dates, fx_values = rates.get(currency, ([], []))
            index = bisect_right(fx_dates, price_date) - 1
            if index < 0:
                raise RuntimeError(
                    f"No {currency}/CHF rate on or before {price_date} for {product}; run update"
                )
            if (date.fromisoformat(price_date) - date.fromisoformat(fx_dates[index])).days > 7:
                raise RuntimeError(
                    f"{currency}/CHF rate is more than 7 days old for {product} on {price_date}; run update"
                )
            factors.append(fx_values[index])

        converted = df.with_columns(pl.Series("chf_per_unit", factors))
        converted = converted.with_columns(
            [(pl.col(column) * pl.col("chf_per_unit")).alias(column)
             for column in ("open", "close") if column in df.columns]
        )
        return converted.drop("chf_per_unit")

    def _period_cutoff(self, days: int):
        """Anchor all period queries to the latest date in the database."""
        latest = self.conn.execute("SELECT MAX(date) FROM market_data").fetchone()[0]
        if latest is None:
            return None
        return (date.fromisoformat(latest) - timedelta(days=days)).isoformat()

    def get_product_price_history(self, product: str, days: int = None) -> pl.DataFrame:
        """Get historical price data for a product, converted to CHF.

        Args:
            product: Product symbol (e.g., 'AAPL')
            days: Optional number of calendar days before the database's latest date

        Returns:
            Polars DataFrame with columns: date, close, open, volume
        """
        # Build the date filter if days is specified
        date_filter = ""
        params = (product,)
        if days is not None:
            cutoff_date = self._period_cutoff(days)
            if cutoff_date is not None:
                date_filter = "AND date >= ?"
                params = (product, cutoff_date)

        query = f"""
            SELECT productId, date, close, open, volume
            FROM market_data
            WHERE productId = ?
            {date_filter}
            ORDER BY date ASC
        """
        df = pl.read_database(query, self.conn, execute_options={"parameters": params})
        if not df.is_empty():
            df = self._convert_prices_to_chf(df).drop("productId")
            df = df.with_columns([pl.col("date").str.to_date("%Y-%m-%d").alias("date")])
        return df

    def get_product_statistics(
        self, product: str, days: int = None
    ) -> Dict[str, float]:
        """Get CHF price statistics for a specific product.

        Args:
            product: Product symbol (e.g., 'AAPL')
            days: Optional number of calendar days before the database's latest date

        Returns:
            Dictionary containing highest_close, latest_close, lowest_after_peak, and peak_date
        """
        history = self.get_product_price_history(product, days)
        if history.is_empty():
            return {}
        closes = history["close"].to_list()
        highest_close = max(closes)
        peak_index = closes.index(highest_close)
        return {
            "highest_close": highest_close,
            "latest_close": closes[-1],
            "lowest_after_peak": min(closes[peak_index:]),
            "peak_date": history["date"][peak_index].isoformat(),
        }

    def get_price_data_for_period(self, days: int) -> pl.DataFrame:
        """Get market price data for the specified number of days.

        Args:
            days: Number of days to retrieve data for

        Returns:
            Polars DataFrame with dates as index and products as columns (pivoted)
        """
        cursor = self.conn.cursor()

        # Get the latest date in the database
        cursor.execute("SELECT MAX(date) FROM market_data")
        latest_date = cursor.fetchone()[0]

        if not latest_date:
            logger.warning("No data found in database")
            return pl.DataFrame()

        # Calculate start date
        end_date = datetime.strptime(latest_date, "%Y-%m-%d")
        start_date = end_date - timedelta(days=days)

        # Get data for the specified period
        query = """
            SELECT productId, date, close 
            FROM market_data 
            WHERE date >= ? AND date <= ?
            ORDER BY productId, date
        """
        df = pl.read_database(
            query,
            self.conn,
            execute_options={
                "parameters": (start_date.strftime("%Y-%m-%d"), latest_date)
            },
        )

        if df.is_empty():
            logger.warning(f"No data found for the last {days} days")
            return pl.DataFrame()

        df = self._convert_prices_to_chf(df)
        # Convert date column
        df = df.with_columns([pl.col("date").str.to_date("%Y-%m-%d").alias("date")])

        # Pivot to have products as columns
        price_data = df.pivot(index="date", columns="productId", values="close")

        logger.debug(
            f"\tRetrieved data for {price_data.width - 1} products over {len(price_data)} days"
        )
        return price_data

    def get_all_products_data_polars(
        self, volatility_days: int = None, period_days: int = None
    ) -> pl.DataFrame:
        """Get CHF price data for all products using Polars (vectorized).

        Args:
            volatility_days: Number of days for volatility calculation window
            period_days: Number of days for statistics calculation window

        Returns:
            Polars DataFrame with columns: productId, date, close, open, volume
            Data is sorted by productId and date for efficient group operations
        """
        # Determine which window to use (take the larger one to fetch all needed data)
        days_to_fetch = None
        if volatility_days is not None and period_days is not None:
            days_to_fetch = max(volatility_days, period_days)
        elif volatility_days is not None:
            days_to_fetch = volatility_days
        elif period_days is not None:
            days_to_fetch = period_days

        # Build query
        if days_to_fetch is not None:
            # Get latest date first
            cursor = self.conn.cursor()
            cursor.execute("SELECT MAX(date) FROM market_data")
            latest_date_result = cursor.fetchone()

            if not latest_date_result or not latest_date_result[0]:
                logger.warning("No data found in database")
                return pl.DataFrame()

            latest_date = datetime.strptime(latest_date_result[0], "%Y-%m-%d")
            start_date = latest_date - timedelta(days=days_to_fetch)

            query = """
                SELECT productId, date, close, open, volume
                FROM market_data
                WHERE date >= ?
                ORDER BY productId, date
            """
            params = (start_date.strftime("%Y-%m-%d"),)
        else:
            # Fetch all data
            query = """
                SELECT productId, date, close, open, volume
                FROM market_data
                ORDER BY productId, date
            """
            params = ()

        # Execute query and load directly into Polars
        df = pl.read_database(query, self.conn, execute_options={"parameters": params})

        if df.is_empty():
            return pl.DataFrame()

        df = self._convert_prices_to_chf(df)

        # Convert date column to proper date type
        df = df.with_columns([pl.col("date").str.to_date("%Y-%m-%d").alias("date")])

        logger.debug(
            f"\tFetched {len(df)} rows for {df.n_unique('productId')} products using Polars"
        )
        return df

    def get_database_summary(self) -> Dict[str, any]:
        """Get summary statistics of the database.

        Returns:
            Dictionary containing database summary information
        """
        cursor = self.conn.cursor()

        # Get total records
        cursor.execute("SELECT COUNT(*) FROM market_data")
        total_records = cursor.fetchone()[0]

        # Get unique products
        cursor.execute("SELECT COUNT(DISTINCT productId) FROM market_data")
        unique_products = cursor.fetchone()[0]

        # Get date range
        cursor.execute("SELECT MIN(date), MAX(date) FROM market_data")
        min_date, max_date = cursor.fetchone()

        # Get records per product
        cursor.execute("""
            SELECT productId, COUNT(*) as record_count 
            FROM market_data 
            GROUP BY productId 
            ORDER BY record_count DESC
        """)
        records_per_product = dict(cursor.fetchall())

        return {
            "total_records": total_records,
            "unique_products": unique_products,
            "date_range": (min_date, max_date),
            "records_per_product": records_per_product,
        }

    def create_table(self):
        """Create price, product, and FX tables if they do not exist."""
        create_table_sql = """
        CREATE TABLE IF NOT EXISTS market_data (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            productId TEXT NOT NULL,
            date DATE NOT NULL,
            open REAL,
            close REAL,
            volume INTEGER,
            UNIQUE(productId, date)
        );
        """

        try:
            cursor = self.conn.cursor()
            cursor.execute(create_table_sql)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS products (
                    productId TEXT PRIMARY KEY,
                    ibkr TEXT NOT NULL,
                    currency TEXT NOT NULL
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS fx_rates (
                    currency TEXT NOT NULL,
                    date DATE NOT NULL,
                    chf_per_unit REAL NOT NULL CHECK (chf_per_unit > 0),
                    PRIMARY KEY (currency, date)
                )
            """)
            self.conn.commit()
            logger.debug("Market data table created successfully")
        except sqlite3.Error as e:
            logger.error(f"Error creating table:\n\t\t{e}")
            sys.exit(1)

    def insert_market_data(self, symbol: str, data) -> int:
        """Insert market data for a symbol into the database.

        Args:
            symbol: Stock symbol
            data: Historical data DataFrame from yfinance (pandas or polars)

        Returns:
            Number of records inserted
        """
        # Convert pandas to polars if needed (yfinance returns pandas)
        if hasattr(data, "empty"):  # pandas DataFrame
            if data.empty:
                return 0
            # Convert pandas to polars
            df = pl.from_pandas(data.reset_index())
        elif hasattr(data, "is_empty"):  # polars DataFrame
            if data.is_empty():
                return 0
            df = data
        else:
            raise TypeError("Market data must be a pandas or Polars DataFrame")

        records = []
        for index, row in enumerate(df.iter_rows(named=True), 1):
            try:
                date_val = row.get("Date") or row.get("date")
                if isinstance(date_val, datetime):
                    date_str = date_val.date().isoformat()
                elif isinstance(date_val, date):
                    date_str = date_val.isoformat()
                else:
                    date_str = date.fromisoformat(str(date_val)).isoformat()
                open_price = float(row["Open"])
                close_price = float(row["Close"])
                volume = int(row["Volume"])
                if not (math.isfinite(open_price) and math.isfinite(close_price)):
                    raise ValueError("prices must be finite")
                if open_price <= 0 or close_price <= 0 or volume < 0:
                    raise ValueError("prices must be positive and volume nonnegative")
                records.append((symbol, date_str, open_price, close_price, volume))
            except (KeyError, TypeError, ValueError, OverflowError) as e:
                raise ValueError(f"Invalid market data for {symbol} at row {index}: {e}") from e

        with self.conn:
            self.conn.executemany(
                """INSERT OR REPLACE INTO market_data
                   (productId, date, open, close, volume)
                   VALUES (?, ?, ?, ?, ?)""",
                records,
            )
        logger.debug(f"\tStored {len(records)} records for {symbol}")
        return len(records)

    def get_latest_date_for_product(self, symbol: str) -> date:
        """Get the latest date for a given product in the database.

        Args:
            symbol: Product symbol

        Returns:
            Latest date as date object, or date(1900, 1, 1) if no data exists
        """
        cursor = self.conn.cursor()
        cursor.execute(
            """
            SELECT MAX(date) FROM market_data WHERE productId = ?
        """,
            (symbol,),
        )
        result = cursor.fetchone()[0]
        # Convert string to date object
        return datetime.strptime(result if result else "1900-01-01", "%Y-%m-%d").date()

    def print_database_summary(self):
        """Print a comprehensive summary of the data in the database."""
        try:
            summary = self.get_database_summary()

            logger.info("\n=== Data Summary ===")
            logger.info(f"Total records: {summary['total_records']}")
            logger.info(f"Unique products: {summary['unique_products']}")

            if summary["date_range"][0] and summary["date_range"][1]:
                logger.info(
                    f"Date range: {summary['date_range'][0]} to {summary['date_range'][1]}"
                )

            logger.info("\nRecords per product:")
            for product, count in summary["records_per_product"].items():
                logger.info(f"  {product}: {count}")

        except sqlite3.Error as e:
            logger.error(f"Error getting data summary:\n\t\t{e}")

    def check_data_exists(self) -> bool:
        """Check if any data exists in the database.

        Returns:
            True if data exists, False otherwise
        """
        cursor = self.conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM market_data")
        count = cursor.fetchone()[0]
        return count > 0
