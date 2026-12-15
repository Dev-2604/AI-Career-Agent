
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


class DiscoveredJob(BaseModel):
    """Provider-independent representation of a discovered job."""

    model_config = ConfigDict(str_strip_whitespace=True)

    source_name: str = Field(min_length=1, max_length=100)
    external_id: str = Field(min_length=1, max_length=255)

    title: str = Field(min_length=1, max_length=255)
    company: str = Field(min_length=1, max_length=255)

    location: str | None = Field(default=None, max_length=255)
    country: str | None = Field(default=None, max_length=100)
    remote_type: str | None = Field(default=None, max_length=50)

    description: str | None = None
    employment_type: str | None = Field(default=None, max_length=100)
    experience_level: str | None = Field(default=None, max_length=100)

    salary_min: float | None = Field(default=None, ge=0)
    salary_max: float | None = Field(default=None, ge=0)
    salary_currency: str | None = Field(default=None, max_length=10)

    posted_at: datetime | None = None

    source_url: HttpUrl | None = None
    application_url: HttpUrl

