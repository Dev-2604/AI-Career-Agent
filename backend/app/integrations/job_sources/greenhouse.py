
import httpx

from app.integrations.job_sources.base import (
    JobSourceAdapter,
    JobSourceError,
)
from app.schemas.discovered_job import DiscoveredJob


class GreenhouseAdapter(JobSourceAdapter):
    source_name = "greenhouse"

    BASE_URL = "https://boards-api.greenhouse.io/v1/boards"

    def __init__(
        self,
        board_token: str,
        company_name: str,
        timeout: float = 15.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if not board_token.strip():
            raise ValueError("Greenhouse board token cannot be empty.")

        if not company_name.strip():
            raise ValueError("Company name cannot be empty.")

        self.board_token = board_token.strip()
        self.company_name = company_name.strip()
        self.timeout = timeout
        self.transport = transport

    async def fetch_jobs(self) -> list[DiscoveredJob]:
        url = (
            f"{self.BASE_URL}/"
            f"{self.board_token}/jobs"
        )

        try:
            async with httpx.AsyncClient(
    timeout=self.timeout,
    transport=self.transport,
) as client:
                response = await client.get(
                    url,
                    params={"content": "true"},
                )
                response.raise_for_status()
                payload = response.json()

        except httpx.TimeoutException as exc:
            raise JobSourceError(
                "Greenhouse request timed out."
            ) from exc

        except httpx.HTTPStatusError as exc:
            raise JobSourceError(
                f"Greenhouse returned HTTP {exc.response.status_code}."
            ) from exc

        except httpx.HTTPError as exc:
            raise JobSourceError(
                "Could not connect to Greenhouse."
            ) from exc

        except ValueError as exc:
            raise JobSourceError(
                "Greenhouse returned invalid JSON."
            ) from exc

        if not isinstance(payload, dict):
            raise JobSourceError(
                "Greenhouse returned an unexpected response."
            )

        jobs = payload.get("jobs")

        if not isinstance(jobs, list):
            raise JobSourceError(
                "Greenhouse response does not contain a jobs list."
            )

        normalized_jobs: list[DiscoveredJob] = []

        for item in jobs:
            if not isinstance(item, dict):
                continue

            job_id = item.get("id")
            title = item.get("title")
            application_url = item.get("absolute_url")

            if not job_id or not title or not application_url:
                continue

            location_data = item.get("location") or {}
            location = (
                location_data.get("name")
                if isinstance(location_data, dict)
                else None
            )

            description = item.get("content")

            try:
                normalized_jobs.append(
                    DiscoveredJob(
                        source_name=self.source_name,
                        external_id=str(job_id),
                        title=title,
                        company=self.company_name,
                        location=location,
                        description=description,
                        source_url=application_url,
                        application_url=application_url,
                    )
                )
            except Exception:
                # Skip malformed individual records without losing
                # the other valid jobs in the provider response.
                continue

        return normalized_jobs

