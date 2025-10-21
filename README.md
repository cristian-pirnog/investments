# Market Watcher

A command-line tool for managing and analyzing market data from Yahoo Finance with SQLite storage.

## Features

- **Four main commands via CLI:**
  - `init`: Initialize database with historical data (default: 5 years)
  - `update`: Update database with latest market data for existing and new products
  - `plot`: Plot price history for a specific product
  - `analyse`: Analyze market data with three sub-commands:
    - `performance`: Calculate and display performance analysis including drawdown and recovery for all products
    - `covmat`: Calculate covariance matrix of returns and plot as heatmap
    - `corr`: Calculate correlation matrix of returns and plot as heatmap
- Fetches data from Yahoo Finance API
- Reads product symbols from a configurable file (`resources/products.txt`)
- Stores data in SQLite with the following schema:
  - `productId`: Stock symbol (e.g., AAPL)
  - `date`: Trading date
  - `openBidPrice`: Opening price (approximated from Yahoo Finance Open price)
  - `openAskPrice`: Opening price (approximated from Yahoo Finance Open price)
  - `closeBidPrice`: Closing price (approximated from Yahoo Finance Close price)
  - `closeAskPrice`: Closing price (approximated from Yahoo Finance Close price)
  - `volume`: Trading volume

## Setup

1. Install pixi (if not already installed):
   ```bash
   curl -fsSL https://pixi.sh/install.sh | bash
   ```

2. Install dependencies:
   ```bash
   pixi install
   ```

3. Customize the product list by editing `products.txt` (one symbol per line)

## Usage

The Market Watcher CLI provides three main commands:

### Initialize Database
```bash
pixi run init      # Initialize with 5 years of data (default)
pixi run init-1y   # Initialize with 1 year of data
pixi run init-2y   # Initialize with 2 years of data
```
- Creates the SQLite database and table structure
- Fetches historical data for all products in `products.txt`
- Stores the data in the database
- Default: 5 years of historical data

You can also specify custom periods:
```bash
pixi run python investments/main.py init --period 3y   # 3 years of data
pixi run python investments/main.py init --period 10y  # 10 years of data
pixi run python investments/main.py init --period 6m   # 6 months of data
```

### Update Market Data
```bash
pixi run update
```
- Updates existing products with the latest market data
- Adds historical data for any new products found in `products.txt`
- Only fetches data newer than what's already stored

### Cleanup Database
```bash
pixi run cleanup
```
- Removes products from the database that are no longer in `products.txt`
- Useful when you remove products from your watchlist
- Shows the number of records deleted for each product
- Safe to run - only removes products not in the current products file

**Example use case**: If you remove a product from `products.txt`, run this command to clean up its historical data from the database.

### Plot Product Prices
```bash
pixi run plot              # Interactive: Select from list of available products
pixi run plot AAPL         # Direct: Plot specific product by symbol
pixi run plot-1y           # Interactive selection for last 1 year
pixi run plot-6m           # Interactive selection for last 6 months
pixi run plot-90d          # Interactive selection for last 90 days
```
- Displays an interactive plot of historical price data for a product
- Shows closing price trend over time with visual markers:
  - Green triangle (▲) for peak price
  - Red triangle (▼) for lowest price after peak
  - Yellow circle (●) for latest/current price
- Includes a performance metrics box showing:
  - Peak price, latest price, and lowest price
  - Drawdown percentage (decline from peak)
  - Recovery percentage (recovery from lowest point)
- Includes volume chart with color-coded bars (green for up days, red for down days)
- If no product is specified, displays a list of available products for selection
- Select by product name or index number from the list
- Default: plots all historical data

Limit plot to a specific time period using the `--period` option:
```bash
pixi run python investments/main.py plot TSLA --period 1y   # Last 1 year
pixi run python investments/main.py plot NVDA --period 6m   # Last 6 months
pixi run python investments/main.py plot META --period 90d  # Last 90 days
pixi run python investments/main.py plot GOOG --period 2y   # Last 2 years
```

Period format: `<number><suffix>` where suffix is:
- `y` for years (e.g., `1y`, `2y`, `5y`)
- `m` for months (e.g., `6m`, `12m`)
- `d` for days (e.g., `30d`, `90d`, `180d`)

Example with direct product specification:
```bash
pixi run python investments/main.py plot TSLA
```

Example with interactive selection:
```bash
$ pixi run plot
=== Available Products ===
  1. AAPL
  2. GOOGL
  3. MSFT
  4. TSLA
  ...

Select a product (by number or name, 'q' to quit): 4
Fetching price data for TSLA...
Plotting 521 data points from 2023-10-12 to 2025-10-12
Displaying plot... (close the plot window to continue)
```

### Analyze Market Data

The analyze command has three sub-commands:

#### Performance Analysis
```bash
pixi run analyse-performance
```
- Calculates performance metrics for each product including:
  - Peak price (highest historical close)
  - Current price (latest close)
  - Lowest price after peak
  - Drawdown % (decline from peak to current)
  - Recovery % (recovery from lowest to current)
- Displays results in a formatted table sorted by drawdown percentage
- Shows summary statistics including average drawdown and recovery
- Default: analyzes all historical data

Limit analysis to a specific time period:
```bash
pixi run analyse-performance-1y                      # Last 1 year
pixi run python investments/main.py analyse performance --period 2y  # Last 2 years
pixi run python investments/main.py analyse performance --period 5y  # Last 5 years
pixi run python investments/main.py analyse performance --period 6m  # Last 6 months
```

#### Covariance Matrix Analysis
```bash
pixi run analyse-covmat
```
- Calculates covariance matrix of returns for all products
- Creates and displays a heatmap visualization
- Saves the heatmap as a PNG file in the `outputs/` directory
- Shows summary statistics of covariances
- Default: analyzes 252 days (1 trading year)

#### Correlation Matrix Analysis
```bash
pixi run analyse-corr
```
- Calculates correlation matrix of returns for all products
- Creates and displays a heatmap visualization
- Saves the heatmap as a PNG file in the `outputs/` directory
- Shows summary statistics of correlations
- Default: analyzes 252 days (1 trading year)

### Direct Python Usage
You can also run commands directly:
```bash
pixi run python investments/main.py init                            # Initialize with 5 years (default)
pixi run python investments/main.py init --period 2y                # Initialize with 2 years
pixi run python investments/main.py update
pixi run python investments/main.py cleanup                         # Remove products not in products.txt
pixi run python investments/main.py plot                            # Interactive product selection (all time)
pixi run python investments/main.py plot TSLA                       # Plot specific product (all time)
pixi run python investments/main.py plot TSLA --period 1y           # Plot last 1 year
pixi run python investments/main.py plot NVDA --period 6m           # Plot last 6 months
pixi run python investments/main.py plot META --period 90d          # Plot last 90 days
pixi run python investments/main.py analyse performance             # All historical data
pixi run python investments/main.py analyse performance --period 1y # Last 1 year
pixi run python investments/main.py analyse covmat
pixi run python investments/main.py analyse covmat --days 500       # Custom number of days
pixi run python investments/main.py analyse corr
```

### Command Options
All commands support custom database and products file paths:
```bash
pixi run python investments/main.py init --db-path custom.db --products-file my_products.txt --period 3y
pixi run python investments/main.py update --db-path custom.db --products-file my_products.txt
pixi run python investments/main.py cleanup --db-path custom.db --products-file my_products.txt
pixi run python investments/main.py plot --db-path custom.db AAPL
pixi run python investments/main.py plot --db-path custom.db --period 1y TSLA
pixi run python investments/main.py analyse performance --db-path custom.db
pixi run python investments/main.py analyse performance --db-path custom.db --period 2y
pixi run python investments/main.py analyse covmat --db-path custom.db --days 100
```

## Project Structure

The project follows a modular design with organized directory structure:

```
market-watcher/
├── investments/              # Python source code
│   ├── __init__.py          # Package initialization
│   ├── main.py              # Main CLI entry point
│   ├── init_db.py           # Database initialization command
│   ├── update.py            # Data update command
│   ├── analyse_performance.py  # Performance analysis command
│   ├── analyse_covmat.py    # Covariance matrix analysis command
│   ├── plot_prices.py       # Price plotting command
│   ├── market_data.py       # Core database operations class
│   └── common/              # Common utilities
│       ├── cli_utils.py     # CLI helper functions
│       ├── error_handling.py # Error handling utilities
│       ├── file_utils.py    # File operations
│       ├── logging_utils.py # Logging configuration
│       └── yahoo_finance_utils.py # Yahoo Finance API client
├── resources/               # Configuration and resource files
│   └── products.txt         # Stock symbols list (one per line)
├── outputs/                 # Generated output files (git-ignored)
│   └── *.png               # Covariance matrix heatmaps and other plots
├── pyproject.toml           # Project configuration and dependencies
├── README.md                # Project documentation
└── market_data.db          # SQLite database (created at runtime)
```

## Note on Bid/Ask Prices

Yahoo Finance provides OHLC (Open, High, Low, Close) data rather than real-time bid/ask spreads. This program uses:
- Open price as both `openBidPrice` and `openAskPrice`
- Close price as both `closeBidPrice` and `closeAskPrice`

This is a reasonable approximation for historical analysis purposes.

## Dependencies

This project includes the following key dependencies:
- **yfinance**: Yahoo Finance API client for market data
- **pandas**: Data manipulation and analysis
- **click**: Command-line interface framework
- **matplotlib**: Plotting library for visualizations
- **seaborn**: Statistical data visualization (for heatmaps)
- **numpy**: Numerical computing
- **tabulate**: Pretty-print tabular data
- **curl-cffi**: HTTP client library with modern TLS support
- **sqlite3**: Database (built into Python)

## Why Pixi?

This project uses [pixi](https://pixi.sh/) for dependency management, which provides:
- Cross-platform reproducible environments
- Fast dependency resolution using conda-forge packages
- Built-in task runner
- Lock file for exact reproducibility
- No need for separate virtual environment management

## Sample Output

### Initialize Command
```bash
$ pixi run init-2y
Initializing market data database with 2 years of data...
Connected to database: market_data.db
Market data table created successfully
Read 10 products from products.txt

Processing 1/10: AAPL
Fetched 521 records for AAPL (2 years)
Stored 521 records for AAPL

=== Data Summary ===
Total records: 5210
Unique products: 10
Date range: 2023-10-12 to 2025-10-12
✅ Database initialization completed!
```

### Update Command
```bash
$ pixi run update
Updating market data...
Found 10 existing products to update
Found 0 new products to add

Updating AAPL...
Fetched 5 new records for AAPL
Added 5 new records for AAPL
✅ Market data update completed!
```

### Analyse Performance Command
```bash
$ pixi run analyse-performance
Analyzing market performance (all historical data)...

=== Performance Analysis ===
╭───────────┬──────────┬────────────┬────────────┬──────────────┬──────────────╮
│ Product   │ Peak $   │ Latest $   │ Lowest $   │ Drawdown %   │ Recovery %   │
├───────────┼──────────┼────────────┼────────────┼──────────────┼──────────────┤
│ TSLA      │ $479.86  │ $439.31    │ $221.86    │ 8.45%        │ 98.01%       │
├───────────┼──────────┼────────────┼────────────┼──────────────┼──────────────┤
│ NVDA      │ $192.57  │ $183.22    │ $179.83    │ 4.86%        │ 1.89%        │
├───────────┼──────────┼────────────┼────────────┼──────────────┼──────────────┤
│ META      │ $789.47  │ $716.92    │ $705.30    │ 9.19%        │ 1.65%        │
├───────────┼──────────┼────────────┼────────────┼──────────────┼──────────────┤
│ AAPL      │ $237.49  │ $225.77    │ $218.45    │ 4.94%        │ 3.35%        │
╰───────────┴──────────┴────────────┴────────────┴──────────────┴──────────────╯

=== Summary ===
Total products analyzed: 21
Average drawdown: 5.45%
Maximum drawdown: 34.27%
Minimum drawdown: 0.28%
Average recovery: 9.81%
✅ Performance analysis completed!
```

### Analyse Covariance Matrix Command
```bash
$ pixi run analyse-covmat
Analyzing covariance matrix for the last 252 days...
Connected to database: market_data.db
Retrieved data for 10 products over 252 days
Calculated returns for 10 products over 251 trading days
Calculated 10x10 covariance matrix

=== Covariance Matrix Summary ===
Products analyzed: AAPL, GOOGL, MSFT, AMZN, TSLA, NVDA, META, NFLX, SPY, QQQ
Average covariance: 0.032451
Maximum covariance: 0.156743
Minimum covariance: 0.008932
Covariance matrix heatmap saved as: outputs/covariance_matrix_252days.png
✅ Covariance analysis completed!
```

### Generate HTML Report

Generate an HTML report with performance analysis and price plots for products meeting specific criteria:

```bash
# Default: products with at least 5% drawdown
python investments/main.py report

# Products with at least 10% drawdown
python investments/main.py report --min-drawdown 10

# Products with at least 20% recovery
python investments/main.py report --min-recovery 20

# Combined filters with custom period and output
python investments/main.py report --min-drawdown 15 --min-recovery 25 --period 1y -o my_report.html
```

**Options:**
- `--min-drawdown`: Minimum drawdown percentage to include products (e.g., `10` for 10%)
- `--min-recovery`: Minimum recovery percentage to include products (e.g., `20` for 20%)
- `--period`: Limit analysis to a specific period (e.g., `1y`, `6m`, `90d`). Default: all historical data
- `-o, --output`: Output HTML file path (default: `outputs/report.html`)
- `--db-path`: Path to the database file
- `-v, --verbose`: Print detailed information during generation

**Report Contents:**
- Performance summary table with all filtered products
- Individual product sections with:
  - Key statistics (peak, latest, lowest prices, drawdown %, recovery %)
  - Price history plot with visual markers for peak, lowest, and latest prices
- Responsive HTML design with modern styling
- Plots saved to `plots/` subdirectory relative to the report file

**Pixi shortcuts:**
```bash
pixi run report                    # Generate report (default: 5% drawdown)
pixi run report-10                 # Generate report (10% drawdown filter)
pixi run report-recovery           # Generate report (20% recovery filter)
```

**Example output:**
```bash
$ pixi run report --min-drawdown 10 --period 6m
Generating HTML report...
Found 2 products meeting criteria
Generating plot for ONON...        ✅
Generating plot for UBSG.SW...     ✅

✅ Report generated: outputs/report.html
   Products included: 2
   Plots generated: 2
```

The generated HTML report includes:
- A header with generation time, period, and filter criteria
- A sortable performance table
- Individual sections for each product with detailed statistics and price charts
- Professional styling with responsive design

