from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, field_validator

class ReportCreate(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        strict=True,
    )

    title: str = Field(min_length=1, max_length=200)

    classification: Literal[
        "public",
        "internal",
        "confidential",
    ]

    rows: int = Field(ge=0, le=2147483647)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value):
        if not value.strip():
            raise ValueError("Title is blank")
        if "\x00" in value:
            raise ValueError("Title contains a null character")
        return value
