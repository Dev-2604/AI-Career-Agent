
from abc import ABC, abstractmethod

from app.schemas.discovered_job import DiscoveredJob


class JobSourceError(Exception):
    """Raised when a job source cannot be queried or parsed."""


class JobSourceAdapter(ABC):
    """Contract implemented by each external job source."""

    source_name: str

    @abstractmethod
    async def fetch_jobs(self) -> list[DiscoveredJob]:
        """Fetch and normalize jobs from the external provider."""
        raise NotImplementedError

