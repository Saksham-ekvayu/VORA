from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StartSchedulerRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    framework_id: str | None = Field(default=None, alias="frameworkId")
    scheduler_type: Literal["interval", "cron"] = "interval"
    minutes: int | None = 1
    hour: int | None = None
    minute: int | None = None
    start_date: str | None = None
    end_date: str | None = None
