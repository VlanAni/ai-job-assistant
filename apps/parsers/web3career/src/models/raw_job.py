from datetime import datetime

from pydantic import BaseModel


class RawWeb3Job(BaseModel):
    job_id: str
    url: str
    html: str
    fetched_at: datetime
    listing_age_text: str | None = None
