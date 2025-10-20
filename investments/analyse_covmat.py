#!/usr/bin/env python3
"""
Market Statistics Analysis Module

Handles covariance and correlation matrix analysis and visualization for market data.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path

from common.base_analyzer import BaseMarketAnalyzer


class MarketStatistics(BaseMarketAnalyzer):
    """Handles covariance and correlation matrix analysis of market data."""
    
    def calculate_returns(self, price_data: pd.DataFrame) -> pd.DataFrame:
        """Calculate daily returns from price data."""
        if price_data.empty:
            return pd.DataFrame()
        
        # Calculate percentage returns
        returns = price_data.pct_change(fill_method=None)
        
        # Drop columns (products) with too much missing data (more than 50% NaN)
        threshold = len(returns) * 0.5
        returns = returns.dropna(axis=1, thresh=threshold)
        
        # Drop rows (dates) with any remaining NaN values
        returns = returns.dropna(axis=0)
        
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
    
    def calculate_correlation_matrix(self, returns: pd.DataFrame) -> pd.DataFrame:
        """Calculate the correlation matrix of returns."""
        if returns.empty:
            return pd.DataFrame()
        
        # Calculate correlation matrix
        corr_matrix = returns.corr()
        
        print(f"Calculated {corr_matrix.shape[0]}x{corr_matrix.shape[1]} correlation matrix")
        return corr_matrix
    
    def plot_matrix_heatmap(self, matrix: pd.DataFrame, matrix_type: str, days: int):
        """Plot a matrix (covariance or correlation) as a heatmap."""
        if matrix.empty:
            print("No data to plot")
            return
        
        # Set up the plot
        plt.figure(figsize=(12, 10))
        
        # Configure heatmap based on matrix type
        if matrix_type.lower() == 'covariance':
            cmap = 'RdYlBu_r'
            center = 0
            fmt = '.4f'
            cbar_label = 'Annualized Covariance'
            title = f'Covariance Matrix of Returns\n(Based on {days} days of data)'
            filename_suffix = 'covariance'
        else:  # correlation
            cmap = 'RdBu_r'
            center = 0
            fmt = '.3f'
            cbar_label = 'Correlation Coefficient'
            title = f'Correlation Matrix of Returns\n(Based on {days} days of data)'
            filename_suffix = 'correlation'
        
        # Create heatmap
        sns.heatmap(
            matrix,
            annot=True,
            cmap=cmap,
            center=center,
            square=True,
            fmt=fmt,
            cbar_kws={'label': cbar_label},
            vmin=-1 if matrix_type.lower() == 'correlation' else None,
            vmax=1 if matrix_type.lower() == 'correlation' else None
        )
        
        plt.title(title, fontsize=16, fontweight='bold')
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
        filename = outputs_dir / f'{filename_suffix}_matrix_{days}days.png'
        plt.savefig(filename, dpi=300, bbox_inches='tight')
        print(f"{matrix_type.capitalize()} matrix heatmap saved as: {filename}")
        
        # Show the plot
        plt.show()
    
    def analyze_statistics(self, days: int = 252, include_covariance: bool = True, include_correlation: bool = True):
        """Analyze covariance and/or correlation matrices and create heatmaps."""
        if not include_covariance and not include_correlation:
            print("Error: At least one of covariance or correlation must be included")
            return
            
        analysis_types = []
        if include_covariance:
            analysis_types.append("covariance")
        if include_correlation:
            analysis_types.append("correlation")
            
        print(f"Analyzing {' and '.join(analysis_types)} {'matrix' if len(analysis_types) == 1 else 'matrices'} for the last {days} days...")
        
        self.ensure_connection()
        
        # Get market data
        price_data = self.market_data.get_price_data_for_period(days)
        if price_data.empty:
            return
        
        # Calculate returns
        returns = self.calculate_returns(price_data)
        if returns.empty:
            return
        
        # Calculate and analyze covariance matrix if requested
        if include_covariance:
            cov_matrix = self.calculate_covariance_matrix(returns)
            if not cov_matrix.empty:
                # Display covariance summary statistics
                print("\n=== Covariance Matrix Summary ===")
                print(f"Products analyzed: {', '.join(cov_matrix.columns)}")
                upper_triangle_cov = cov_matrix.values[np.triu_indices_from(cov_matrix.values, k=1)]
                print(f"Average covariance: {upper_triangle_cov.mean():.6f}")
                print(f"Maximum covariance: {upper_triangle_cov.max():.6f}")
                print(f"Minimum covariance: {upper_triangle_cov.min():.6f}")
                
                # Plot covariance heatmap
                self.plot_matrix_heatmap(cov_matrix, 'covariance', days)
        
        # Calculate and analyze correlation matrix if requested
        if include_correlation:
            corr_matrix = self.calculate_correlation_matrix(returns)
            if not corr_matrix.empty:
                # Display correlation summary statistics
                print("\n=== Correlation Matrix Summary ===")
                print(f"Products analyzed: {', '.join(corr_matrix.columns)}")
                upper_triangle_corr = corr_matrix.values[np.triu_indices_from(corr_matrix.values, k=1)]
                print(f"Average correlation: {upper_triangle_corr.mean():.6f}")
                print(f"Maximum correlation: {upper_triangle_corr.max():.6f}")
                print(f"Minimum correlation: {upper_triangle_corr.min():.6f}")
                
                # Identify strongest positive and negative correlations
                max_corr_idx = np.unravel_index(np.argmax(np.triu(corr_matrix.values, k=1)), corr_matrix.shape)
                min_corr_idx = np.unravel_index(np.argmin(np.triu(corr_matrix.values, k=1)), corr_matrix.shape)
                
                if max_corr_idx[0] != max_corr_idx[1]:  # Ensure it's not diagonal
                    max_pair = (corr_matrix.index[max_corr_idx[0]], corr_matrix.columns[max_corr_idx[1]])
                    print(f"Strongest positive correlation: {max_pair[0]} - {max_pair[1]} ({upper_triangle_corr.max():.3f})")
                
                if min_corr_idx[0] != min_corr_idx[1]:  # Ensure it's not diagonal
                    min_pair = (corr_matrix.index[min_corr_idx[0]], corr_matrix.columns[min_corr_idx[1]])
                    print(f"Strongest negative correlation: {min_pair[0]} - {min_pair[1]} ({upper_triangle_corr.min():.3f})")
                
                # Plot correlation heatmap
                self.plot_matrix_heatmap(corr_matrix, 'correlation', days)
        
        print(f"\n✅ {' and '.join([t.capitalize() for t in analysis_types])} analysis completed!")
    
    def analyze(self, *args, **kwargs):
        """Implementation of abstract analyze method."""
        return self.analyze_statistics(*args, **kwargs)
    
    def analyze_covariance(self, days: int = 252):
        """Analyze covariance matrix only (for backward compatibility)."""
        self.analyze_statistics(days, include_covariance=True, include_correlation=False)


# CLI functionality has been moved to main.py
# This module now only exports the MarketStatistics class
