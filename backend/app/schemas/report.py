from datetime import datetime

from pydantic import BaseModel, ConfigDict


class RecordOut(BaseModel):
    id: int
    title: str
    record_type: str
    mime_type: str
    ai_summary: str | None
    ai_data: dict | None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
