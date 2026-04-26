from pydantic import BaseModel, Field, field_validator


class XContent(BaseModel):
    body: str = Field(min_length=1, max_length=280)

    @field_validator("body", mode="before")
    @classmethod
    def strip(cls, v: str) -> str:
        return v.strip() if isinstance(v, str) else v
