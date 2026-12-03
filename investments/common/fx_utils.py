"""Fetch and store historical rates needed for CHF analysis."""

from datetime import date, timedelta


def refresh_fx_rates(market_data, yahoo_client):
    """Refresh CHF conversion rates over every non-CHF product's price history."""
    market_data.require_currency_for_all_products()
    for currency, first_date, last_date in market_data.get_fx_requirements():
        start = date.fromisoformat(first_date) - timedelta(days=7)
        end = date.fromisoformat(last_date) + timedelta(days=1)
        history = yahoo_client.fetch_fx_rates(currency, start.isoformat(), end.isoformat())
        if history.empty:
            raise RuntimeError(f"No {currency}/CHF exchange rates available")
        market_data.insert_fx_rates(currency, history)
    # Complete successfully only when every stored price can be analyzed in CHF.
    market_data.get_all_products_data_polars()
