#!/usr/bin/env python3
"""
Logging Utilities

Provides a singleton logging manager for consistent logging across the application.
"""

import logging
from typing import Dict


class LoggingManager:
    """Singleton class to manage module-specific loggers."""
    
    _instance = None
    _loggers: Dict[str, logging.Logger] = {}
    _configured = False
    _verbose = False
    _handler = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(LoggingManager, cls).__new__(cls)
        return cls._instance
    
    def configure(self, verbose: bool = False):
        """Configure logging for module-specific loggers only.
        
        Args:
            verbose: If True, set logging level to DEBUG, otherwise INFO
        """
        self._verbose = verbose
        level = logging.DEBUG if verbose else logging.INFO
        
        # Set up a handler if not already configured
        if not self._configured:
            # Create a simple console handler
            self._handler = logging.StreamHandler()
            self._handler.setLevel(logging.DEBUG)  # Handler accepts all levels
            formatter = logging.Formatter('%(message)s')
            self._handler.setFormatter(formatter)
            self._configured = True
        
        # Apply level to all existing loggers
        for logger in self._loggers.values():
            logger.setLevel(level)
            if self._handler not in logger.handlers:
                logger.addHandler(self._handler)
            # Prevent propagation to root logger
            logger.propagate = False
    
    def get_logger(self, name: str) -> logging.Logger:
        """Get or create a logger for the specified module.
        
        Args:
            name: Module name (typically __name__)
            
        Returns:
            Logger instance for the module
        """
        if name not in self._loggers:
            logger = logging.getLogger(name)
            
            # Apply current configuration if already configured
            if self._configured:
                level = logging.DEBUG if self._verbose else logging.INFO
                logger.setLevel(level)
                if self._handler not in logger.handlers:
                    logger.addHandler(self._handler)
                logger.propagate = False
            
            self._loggers[name] = logger
        
        return self._loggers[name]


# Convenience function to get a logger
def get_logger(name: str) -> logging.Logger:
    """Get a logger for the specified module.
    
    Args:
        name: Module name (typically __name__)
        
    Returns:
        Logger instance for the module
    """
    manager = LoggingManager()
    return manager.get_logger(name)
