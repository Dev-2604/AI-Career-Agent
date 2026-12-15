
import asyncio

import httpx
import pytest

from app.integrations.job_sources import (
    GreenhouseAdapter,
    JobSourceError,
)


def test_greenhouse_fetches_and_normalizes_jobs():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 123,
                        "title": "AI Engineer",
                        "location": {"name": "Dubai, UAE"},
                        "absolute_url": (
                            "https://boards.greenhouse.io/example/jobs/123"
                        ),
                        "content": "<p>Build AI systems.</p>",
                    }
                ]
            },
        )

    adapter = GreenhouseAdapter(
        board_token="example",
        company_name="Example Company",
        transport=httpx.MockTransport(handler),
    )

    jobs = asyncio.run(adapter.fetch_jobs())

    assert len(jobs) == 1
    assert jobs[0].source_name == "greenhouse"
    assert jobs[0].external_id == "123"
    assert jobs[0].title == "AI Engineer"
    assert jobs[0].company == "Example Company"
    assert jobs[0].location == "Dubai, UAE"
    assert jobs[0].description == "<p>Build AI systems.</p>"


def test_greenhouse_skips_incomplete_job_records():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "jobs": [
                    {
                        "id": 123,
                        "title": "Valid Job",
                        "absolute_url": (
                            "https://boards.greenhouse.io/example/jobs/123"
                        ),
                    },
                    {
                        "id": 456,
                        "title": "Missing Application URL",
                    },
                ]
            },
        )

    adapter = GreenhouseAdapter(
        board_token="example",
        company_name="Example Company",
        transport=httpx.MockTransport(handler),
    )

    jobs = asyncio.run(adapter.fetch_jobs())

    assert len(jobs) == 1
    assert jobs[0].title == "Valid Job"


def test_greenhouse_raises_error_for_http_failure():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    adapter = GreenhouseAdapter(
        board_token="example",
        company_name="Example Company",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(JobSourceError, match="HTTP 503"):
        asyncio.run(adapter.fetch_jobs())


def test_greenhouse_rejects_empty_configuration():
    with pytest.raises(ValueError):
        GreenhouseAdapter(
            board_token="",
            company_name="Example Company",
        )

    with pytest.raises(ValueError):
        GreenhouseAdapter(
            board_token="example",
            company_name="",
        )
