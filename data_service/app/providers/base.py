from __future__ import annotations

from abc import ABC
from dataclasses import dataclass


@dataclass(frozen=True)
class ProviderInfo:
    provider_id: str
    name: str
    datasets: tuple[str, ...]
    original_sources: tuple[str, ...]
    status: str = "available"
    notes: str | None = None


class BaseProvider(ABC):
    """Common capability contract for pluggable data collectors.

    A provider may implement only the methods for datasets it supports. The
    orchestration layer checks capabilities instead of importing a concrete
    vendor throughout the application.
    """

    info: ProviderInfo

    def supports(self, dataset: str) -> bool:
        return dataset in self.info.datasets

    def describe(self) -> dict:
        return {
            "provider_id": self.info.provider_id,
            "name": self.info.name,
            "datasets": list(self.info.datasets),
            "original_sources": list(self.info.original_sources),
            "status": self.info.status,
            "notes": self.info.notes,
        }
