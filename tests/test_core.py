"""Offline regression tests for ingestion and performance calculations."""

import sys
import sqlite3
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import polars as pl
from click.testing import CliRunner

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "investments"))

from analyse_performance import MarketAnalyzer
from main import cli
from market_data import MarketData
from update import MarketUpdater
from common.file_utils import Product, read_products_from_file
from common.yahoo_finance_utils import YahooFinanceClient
from common.cli_utils import Period


class MarketDataTests(unittest.TestCase):
    def setUp(self):
        self.market = MarketData(":memory:")
        self.market.create_table()
        self.market.sync_products([Product("TEST", "TEST", "CHF"), Product("OTHER", "OTHER", "CHF")])

    def tearDown(self):
        self.market.close()

    def test_invalid_row_does_not_commit_any_rows(self):
        rows = pl.DataFrame(
            {
                "date": ["2020-01-01", "2020-01-02"],
                "Open": [100.0, 101.0],
                "Close": [101.0, 102.0],
                "Volume": [10, None],
            }
        )
        with self.assertRaisesRegex(ValueError, "row 2"):
            self.market.insert_market_data("TEST", rows)
        count = self.market.conn.execute("SELECT COUNT(*) FROM market_data").fetchone()[0]
        self.assertEqual(count, 0)

    def test_database_error_rolls_back_entire_product(self):
        self.market.conn.execute(
            """CREATE TRIGGER reject_second_day BEFORE INSERT ON market_data
               WHEN NEW.date = '2020-01-02'
               BEGIN SELECT RAISE(ABORT, 'rejected'); END"""
        )
        rows = pl.DataFrame(
            {
                "date": ["2020-01-01", "2020-01-02"],
                "Open": [100.0, 101.0],
                "Close": [101.0, 102.0],
                "Volume": [10, 11],
            }
        )
        with self.assertRaises(sqlite3.IntegrityError):
            self.market.insert_market_data("TEST", rows)
        count = self.market.conn.execute("SELECT COUNT(*) FROM market_data").fetchone()[0]
        self.assertEqual(count, 0)

    def test_chart_and_statistics_use_database_period_window(self):
        rows = pl.DataFrame(
            {
                "date": ["2020-01-01", "2020-01-02", "2020-01-03"],
                "Open": [100.0, 110.0, 120.0],
                "Close": [100.0, 110.0, 120.0],
                "Volume": [10, 11, 12],
            }
        )
        self.market.insert_market_data("TEST", rows)
        self.market.insert_market_data(
            "OTHER",
            pl.DataFrame({
                "date": ["2020-01-04"], "Open": [100.0],
                "Close": [100.0], "Volume": [10],
            }),
        )
        history = self.market.get_product_price_history("TEST", days=1)
        stats = self.market.get_product_statistics("TEST", days=1)
        self.assertEqual(history["date"].to_list(), [date(2020, 1, 3)])
        self.assertEqual(stats["highest_close"], 120.0)
        self.assertEqual(stats["latest_close"], 120.0)


class IngestionTests(unittest.TestCase):
    def test_csv_reader_uses_yahoo_id_and_currency(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.csv"
            products.write_text("IBKR,Yahoo_ID,Currency\nCHSPI, CHSPI.SW, chf\n")
            self.assertEqual(
                read_products_from_file(str(products)),
                [Product("CHSPI", "CHSPI.SW", "CHF")],
            )

    def test_update_adds_new_product(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.csv"
            products.write_text("IBKR,Yahoo_ID,Currency\nBROKER,TEST,CHF\n")
            market = MarketData(":memory:")
            market.create_table()

            class Client:
                def fetch_historical_data(self, symbol, years=2):
                    assert symbol == "TEST"
                    return pd.DataFrame(
                        {"Open": [100.0], "Close": [101.0], "Volume": [10]},
                        index=pd.DatetimeIndex(["2020-01-01"], name="Date"),
                    )

                def close(self):
                    pass

            with patch("update.YahooFinanceClient", Client):
                updater = MarketUpdater(market, str(products))
                try:
                    updater.update_market_data()
                finally:
                    updater.close()
            self.assertEqual(market.get_all_products(), ["TEST"])
            market.close()

    def test_missing_products_file_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as directory:
            result = CliRunner().invoke(
                cli,
                [
                    "init", "--db-path", str(Path(directory) / "data.db"),
                    "--products-file", str(Path(directory) / "missing.csv"),
                ],
            )
            self.assertEqual(result.exit_code, 1)
            self.assertIn("Products file not found", result.output)

    def test_fetch_failure_makes_update_fail(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.csv"
            products.write_text("IBKR,Yahoo_ID,Currency\nTEST,TEST,CHF\n")
            market = MarketData(":memory:")
            market.create_table()

            class Client:
                def fetch_historical_data(self, symbol, years=2):
                    raise ConnectionError("fetch failed")

                def close(self):
                    pass

            with patch("update.YahooFinanceClient", Client):
                updater = MarketUpdater(market, str(products))
                try:
                    with self.assertRaisesRegex(RuntimeError, "Failed to update 1 product"):
                        updater.update_market_data()
                finally:
                    updater.close()
            self.assertEqual(market.get_all_products(), [])
            market.close()

    def test_update_stores_usd_prices_and_chf_fx_rates(self):
        with tempfile.TemporaryDirectory() as directory:
            products = Path(directory) / "products.csv"
            products.write_text("IBKR,Yahoo_ID,Currency\nTEST,TEST,USD\n")
            market = MarketData(":memory:")

            class Client:
                def fetch_historical_data(self, symbol, years=2):
                    return pd.DataFrame(
                        {"Open": [100.0], "Close": [100.0], "Volume": [10]},
                        index=pd.DatetimeIndex(["2020-01-02"], name="Date"),
                    )

                def fetch_fx_rates(self, currency, start, end):
                    assert currency == "USD"
                    return pd.DataFrame(
                        {"Close": [0.9]},
                        index=pd.DatetimeIndex(["2020-01-01"], name="Date"),
                    )

                def close(self):
                    pass

            with patch("update.YahooFinanceClient", Client):
                updater = MarketUpdater(market, str(products))
                try:
                    updater.update_market_data()
                finally:
                    updater.close()
            raw_close = market.conn.execute(
                "SELECT close FROM market_data WHERE productId = 'TEST'"
            ).fetchone()[0]
            self.assertEqual(raw_close, 100.0)
            self.assertEqual(market.get_product_price_history("TEST")["close"].to_list(), [90.0])
            market.close()


class CurrencyTests(unittest.TestCase):
    def test_yahoo_fx_symbols_quote_chf_per_source_currency(self):
        requested = []

        class Ticker:
            def __init__(self, symbol, session):
                requested.append(symbol)

            def history(self, **kwargs):
                return pd.DataFrame({"Close": [0.9]})

        with patch("common.yahoo_finance_utils.yf.Ticker", Ticker):
            client = YahooFinanceClient()
            try:
                client.fetch_fx_rates("USD", "2020-01-01", "2020-01-02")
                client.fetch_fx_rates("EUR", "2020-01-01", "2020-01-02")
            finally:
                client.close()
        self.assertEqual(requested, ["CHF=X", "EURCHF=X"])

    def test_chf_conversion_uses_latest_prior_rate_in_every_read_path(self):
        market = MarketData(":memory:")
        market.create_table()
        market.sync_products([Product("TEST", "TEST", "USD")])
        market.insert_market_data("TEST", pl.DataFrame({
            "date": ["2020-01-02", "2020-01-03"],
            "Open": [100.0, 100.0], "Close": [100.0, 100.0], "Volume": [10, 10],
        }))
        fx = pd.DataFrame(
            {"Close": [0.9, 1.1]},
            index=pd.DatetimeIndex(["2020-01-01", "2020-01-03"], name="Date"),
        )
        market.insert_fx_rates("USD", fx)
        for values in (
            market.get_product_price_history("TEST")["close"].to_list(),
            market.get_all_products_data_polars()["close"].to_list(),
            market.get_price_data_for_period(1)["TEST"].to_list(),
        ):
            self.assertEqual(len(values), 2)
            self.assertAlmostEqual(values[0], 90.0)
            self.assertAlmostEqual(values[1], 110.0)
        self.assertAlmostEqual(market.get_product_statistics("TEST")["latest_close"], 110.0)
        market.close()

    def test_missing_fx_rate_rejects_analysis(self):
        market = MarketData(":memory:")
        market.create_table()
        market.sync_products([Product("TEST", "TEST", "USD")])
        market.insert_market_data("TEST", pl.DataFrame({
            "date": ["2020-01-02"], "Open": [100.0],
            "Close": [100.0], "Volume": [10],
        }))
        with self.assertRaisesRegex(RuntimeError, "No USD/CHF rate"):
            market.get_product_price_history("TEST")
        market.close()

    def test_stale_fx_rate_rejects_analysis(self):
        market = MarketData(":memory:")
        market.create_table()
        market.sync_products([Product("TEST", "TEST", "USD")])
        market.insert_market_data("TEST", pl.DataFrame({
            "date": ["2020-01-10"], "Open": [100.0],
            "Close": [100.0], "Volume": [10],
        }))
        market.insert_fx_rates(
            "USD",
            pd.DataFrame(
                {"Close": [0.9]},
                index=pd.DatetimeIndex(["2020-01-01"], name="Date"),
            ),
        )
        with self.assertRaisesRegex(RuntimeError, "more than 7 days old"):
            market.get_all_products_data_polars()
        market.close()


class PerformanceTests(unittest.TestCase):
    def test_volatility_window_does_not_limit_all_time_peak(self):
        market = MarketData(":memory:")
        market.create_table()
        market.sync_products([Product("TEST", "TEST", "CHF")])
        market.insert_market_data("TEST", pl.DataFrame({
            "date": ["2024-01-01", "2025-01-10", "2025-01-20", "2025-01-30", "2025-02-01"],
            "Open": [200.0, 100.0, 90.0, 80.0, 95.0],
            "Close": [200.0, 100.0, 90.0, 80.0, 95.0],
            "Volume": [10] * 5,
        }))
        analyzer = MarketAnalyzer(market)
        all_time = analyzer.calculate_volatilities(volatility_days=252).row(0, named=True)
        recent = analyzer.calculate_volatilities(
            period=Period(days=30, description="30 days"), volatility_days=252
        ).row(0, named=True)
        self.assertEqual(all_time["highest_close"], market.get_product_statistics("TEST")["highest_close"])
        self.assertEqual(all_time["highest_close"], 200.0)
        self.assertEqual(recent["highest_close"], market.get_product_statistics("TEST", days=30)["highest_close"])
        self.assertEqual(recent["highest_close"], 100.0)
        market.close()

    def test_trough_is_after_peak_in_both_analysis_paths(self):
        class Market:
            def get_all_products_data_polars(self, **kwargs):
                return pl.DataFrame(
                    {
                        "productId": ["TEST"] * 4,
                        "date": [date(2024, 1, day) for day in range(1, 5)],
                        "close": [50.0, 100.0, 80.0, 90.0],
                    }
                )

        analyzer = MarketAnalyzer(Market())
        for result in (
            analyzer.calculate_drawdowns(),
            analyzer.calculate_volatilities(volatility_days=None),
        ):
            row = result.row(0, named=True)
            self.assertEqual(row["lowest_after_peak"], 80.0)
            self.assertEqual(row["recovery_amount"], 10.0)


if __name__ == "__main__":
    unittest.main()
