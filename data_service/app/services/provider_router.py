from __future__ import annotations

from app.providers.akshare_provider import AkshareProvider
from app.providers.base import BaseProvider
from app.providers.westock_provider import WeStockProvider


class ProviderRouter:
    """Single registry used by APIs, audits and future collectors."""

    def __init__(self, providers: list[BaseProvider] | None = None):
        self.providers = providers or [AkshareProvider(), WeStockProvider()]

    def describe(self) -> list[dict]:
        return [provider.describe() for provider in self.providers]

    def get(self, provider_id: str) -> BaseProvider:
        for provider in self.providers:
            if provider.info.provider_id == provider_id:
                return provider
        raise KeyError(provider_id)

    def plan(self, datasets: list[str]) -> dict[str, list[str]]:
        return {
            dataset: [
                provider.info.provider_id
                for provider in self.providers
                if provider.supports(dataset)
            ]
            for dataset in datasets
        }
