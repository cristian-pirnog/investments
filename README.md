# Market Watcher

A command-line tool for managing and analyzing market data from Yahoo Finance with SQLite storage.

## Features

- **Three main commands via CLI:**
  - `init`: Initialize database with specified years of historical data
  - `update`: Update database with latest market data for existing and new products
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
pixi run init-2y  # Initialize with 2 years of data
pixi run init-5y  # Initialize with 5 years of data
```
- Creates the SQLite database and table structure
- Fetches specified years of historical data for all products in `products.txt`
- Stores the data in the database

You can also specify custom years:
```bash
pixi run python main.py init 3  # 3 years of data
pixi run python main.py init 10 # 10 years of data
```

### Update Market Data
```bash
pixi run update
```
- Updates existing products with the latest market data
- Adds historical data for any new products found in `products.txt`
- Only fetches data newer than what's already stored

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
pixi run python investments/main.py analyse performance --years 2  # Last 2 years
pixi run python investments/main.py analyse performance --years 5  # Last 5 years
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
pixi run python investments/main.py init 2                        # Initialize with 2 years
pixi run python investments/main.py init 5                        # Initialize with 5 years
pixi run python investments/main.py update
pixi run python investments/main.py analyse performance           # All historical data
pixi run python investments/main.py analyse performance --years 1 # Last 1 year
pixi run python investments/main.py analyse covmat
pixi run python investments/main.py analyse covmat --days 500     # Custom number of days
pixi run python investments/main.py analyse corr
```

### Command Options
All commands support custom database and products file paths:
```bash
pixi run python investments/main.py init --db-path custom.db --products-file my_products.txt 3
pixi run python investments/main.py update --db-path custom.db --products-file my_products.txt
pixi run python investments/main.py analyse performance --db-path custom.db
pixi run python investments/main.py analyse performance --db-path custom.db --years 2
pixi run python investments/main.py analyse covmat --db-path custom.db --days 100
```

## Project Structure

The project follows a modular design with organized directory structure:

```
market-watcher/
├── investments/              # Python source code
│   ├── __init__.py          # Package initialization
│   ├── main.py              # Main CLI entry point
│   ├── init_cmd.py          # Database initialization command
│   ├── update_cmd.py        # Data update command
│   ├── analyse_drawdown_cmd.py  # Drawdown analysis command
│   ├── analyse_covmat_cmd.py    # Covariance matrix analysis command
│   ├── market_data.py       # Core database operations class
│   └── init_db.py           # Database initialization utilities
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
