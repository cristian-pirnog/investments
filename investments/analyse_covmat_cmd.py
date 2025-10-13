#!/usr/bin/env python3
"""
Analyse Covariance Matrix Command Module

Handles covariance matrix analysis and visualization for market data.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

from market_data import MarketData


class MarketCovarianceAnalyzer:
    """Handles covariance matrix analysis of market data."""
    
    def __init__(self, db_path: str):
        self.market_data = MarketData(db_path)
    
    def calculate_returns(self, price_data: pd.DataFrame) -> pd.DataFrame:
        """Calculate daily returns from price data."""
        if price_data.empty:
            return pd.DataFrame()
        
        # Calculate percentage returns
        returns = price_data.pct_change(fill_method=None).dropna()
        
        print(f"Calculated returns for {len(returns.columns)} products over {len(returns)} trading days")
        return returns
    
    def calculate_covariance_matrix(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Calculate the covariance matrix of returns."""
        if returns.empty:
            return pd.DataFrame()
        
        # Calculate covariance matrix (multiply by 252 to annualize)
        cov_matrix = returns.cov() * 252
        
        print(f"Calculated {cov_matrix.shape[0]}x{cov_matrix.shape[1]} covariance matrix")
        return cov_matrix
    
    def plot_covariance_heatmap(self, cov_matrix: pd.DataFrame, days: int):
        """Plot the covariance matrix as a heatmap."""
        if cov_matrix.empty:
            print("No data to plot")
            return
        
        # Set up the plot
        plt.figure(figsize=(12, 10))
        
        # Create heatmap
        sns.heatmap(
            cov_matrix,
            annot=True,
            cmap='RdYlBu_r',
            center=0,
            square=True,
            fmt='.4f',
            cbar_kws={'label': 'Annualized Covariance'}
        )
        
        plt.title(f'Covariance Matrix of Returns\n(Based on {days} days of data)', 
                  fontsize=16, fontweight='bold')
        plt.xlabel('Products', fontsize=12)
        plt.ylabel('Products', fontsize=12)
        
        # Rotate labels for better readability
        plt.xticks(rotation=45, ha='right')
        plt.yticks(rotation=0)
        
        # Adjust layout to prevent label cutoff
        plt.tight_layout()
        
        # Create outputs directory if it doesn't exist
        outputs_dir = Path('outputs')
        outputs_dir.mkdir(exist_ok=True)
        
        # Save the plot to outputs directory
        filename = outputs_dir / f'covariance_matrix_{days}days.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"Covariance matrix heatmap saved as: {filename}")
        
        # Show the plot
        plt.show()
    
    def analyze_covariance(self, days: int = 252):
        """Analyze covariance matrix and create heatmap."""
        print(f"Analyzing covariance matrix for the last {days} days...")
        
        self.market_data.connect_db()
        
        # Get market data
        price_data = self.market_data.get_price_data_for_period(days)
        if price_data.empty:
            return
        
        # Calculate returns
        returns = self.calculate_returns(price_data)
        if returns.empty:
            return
        
        # Calculate covariance matrix
        cov_matrix = self.calculate_covariance_matrix(returns)
        if cov_matrix.empty:
            return
        
        # Display summary statistics
        print("\n=== Covariance Matrix Summary ===")
        print(f"Products analyzed: {', '.join(cov_matrix.columns)}")
        print(f"Average covariance: {cov_matrix.values[np.triu_indices_from(cov_matrix.values, k=1)].mean():.6f}")
        print(f"Maximum covariance: {cov_matrix.values[np.triu_indices_from(cov_matrix.values, k=1)].max():.6f}")
        print(f"Minimum covariance: {cov_matrix.values[np.triu_indices_from(cov_matrix.values, k=1)].min():.6f}")
        
        # Plot heatmap
        self.plot_covariance_heatmap(cov_matrix, days)
        
        print("\n✅ Covariance analysis completed!")
    
    def close(self):
        """Close database connection."""
        self.market_data.close()


# CLI functionality has been moved to main.py
# This module now only exports the MarketCovarianceAnalyzer class
