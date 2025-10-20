#!/usr/bin/env python3
"""
Logging Utilities

Provides a singleton logging manager for consistent logging across the application.
"""

import logging


class Logger:
    """Singleton class to manage a shared application logger."""
    
    _instance = None
    _logger: logging.Logger = None
    _configured = False
    _verbose = False
    _handler = None
    _message = ''
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(Logger, cls).__new__(cls)
            # Initialize the logger when creating the singleton
            cls._instance._logger = logging.getLogger('investments')
            cls._instance._handler = logging.StreamHandler()
            cls._instance._handler.setLevel(logging.DEBUG)
            formatter = logging.Formatter('%(message)s')
            cls._instance._handler.setFormatter(formatter)
            cls._instance._logger.addHandler(cls._instance._handler)
            cls._instance._logger.propagate = False
            cls._instance._logger.setLevel(logging.INFO)  # Default to INFO
            cls._instance._configured = True
            cls._instance._message = ''
        return cls._instance
    
    def configure(self, verbose: bool = False):
        """Configure logging for the application logger.
        
        Args:
            verbose: If True, set logging level to DEBUG, otherwise INFO
        """
        self._verbose = verbose
        level = logging.DEBUG if verbose else logging.INFO
        self._logger.setLevel(level)
    
    def get_logger(self) -> logging.Logger:
        """Get the shared application logger.
        
        Returns:
            Logger instance for the application
        """
        return self._logger
    
    def info(self, message: str, keep: bool = False):
        """Log an info message without indentation.
        
        Args:
            message: The message to log
        """
        # In verbose mode or with default newline, use logger
        if keep and not self._verbose:
            self._message += f'{message}'
            return
        
        if self._message:
            message = f'{self._message:35}{message}'
            self._message = ''
        self._logger.info(f'{message}')

    
    def debug(self, message: str):
        """Log a debug message with indentation.
        
        Args:
            message: The message to log
        """
        self._logger.debug(f"\t{message}")
    
    def warning(self, message: str):
        """Log a warning message with indentation.
        
        Args:
            message: The message to log
        """
        self._logger.warning(f"\t{message}")
    
    def error(self, message: str):
        """Log an error message with indentation.
        
        Args:
            message: The message to log
        """
        self._logger.error(f"\t{message}")
    
    def critical(self, message: str):
        """Log a critical message with indentation.
        
        Args:
            message: The message to log
        """
        self._logger.critical(f"\t{message}")


# Convenience functions to get the logger or manager
def get_logger() -> logging.Logger:
    """Get the shared application logger.
    
    Returns:
        logging.Logger instance for the application
    """
    return Logger()
