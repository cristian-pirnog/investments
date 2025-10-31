#!/usr/bin/env python3
"""
Common Error Handling Utilities

Provides reusable error handling patterns for CLI commands.
"""

from functools import wraps
from typing import Callable, Any
from common.constants import CROSS_MARK_FAT

from common.logging_utils import get_logger

logger = get_logger()


def handle_cli_errors(close_method: str = "close"):
    """
    Decorator to handle common CLI errors consistently.

    Args:
        close_method: Name of the method to call for cleanup (default: 'close')
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            # Get the instance (first argument after click context)
            instance = None
            if len(args) > 0:
                # Look for an instance with the close method
                for arg in args:
                    if hasattr(arg, close_method):
                        instance = arg
                        break

            try:
                return func(*args, **kwargs)
            except KeyboardInterrupt:
                print("\n⚠️  Process interrupted by user")
            except Exception as e:
                print(f"{CROSS_MARK_FAT} An error occurred:\n\t\t{e}")
            finally:
                if instance and hasattr(instance, close_method):
                    getattr(instance, close_method)()

        return wrapper

    return decorator


class CLIContextManager:
    """Context manager for CLI operations with consistent error handling."""

    def __init__(self, instance_factory, *factory_args, **factory_kwargs):
        """
        Initialize context manager.

        Args:
            instance_factory: Function or class to create the working instance
            *factory_args: Arguments to pass to instance_factory
            **factory_kwargs: Keyword arguments to pass to instance_factory
        """
        self.instance_factory = instance_factory
        self.factory_args = factory_args
        self.factory_kwargs = factory_kwargs
        self.instance = None

    def __enter__(self):
        """Create and return the working instance."""
        logger.debug(f"Entering context manager for instance: {self.instance_factory}")
        self.instance = self.instance_factory(*self.factory_args, **self.factory_kwargs)
        return self.instance

    def __exit__(self, exc_type, exc_val, exc_tb):
        """Handle cleanup and error reporting."""
        logger.debug(f"Exiting context manager for instance {self.instance_factory}")
        if exc_type is KeyboardInterrupt:
            print("\n⚠️  Process interrupted by user")
        elif exc_type is not None:
            print(f"{CROSS_MARK_FAT} An error occurred: {exc_val}")

        # Always try to close the instance
        if self.instance and hasattr(self.instance, "close"):
            try:
                self.instance.close()
            except Exception as close_error:
                print(f"Warning: Error during cleanup: {close_error}")

        # Suppress the exception (it's been handled)
        return True
