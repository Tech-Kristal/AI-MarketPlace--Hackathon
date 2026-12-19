from __future__ import annotations

from abc import ABC, abstractmethod

from models.customer import Customer
from models.product import Product


class ProviderError(Exception):
    """Base class for all provider failures."""


class TransientProviderError(ProviderError):
    """Temporary failure (timeout, network, 5xx). Safe to retry."""


class RateLimitError(TransientProviderError):
    """Provider asked us to slow down. Retry after a longer wait."""


class PermanentProviderError(ProviderError):
    """Retrying will not help (bad key, bad model name, invalid request)."""


class AIProvider(ABC):
    name: str = "base"

    @abstractmethod
    def evaluate_batch(self, product: Product, customers: list[Customer]) -> str:
        """Return raw text: a JSON array with one evaluation object per customer."""
