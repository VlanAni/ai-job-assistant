from datetime import datetime

from pydantic import BaseModel


class RawHirifyJob(BaseModel):
    job_id: str
    url: str
    html: str
    fetched_at: datetime
