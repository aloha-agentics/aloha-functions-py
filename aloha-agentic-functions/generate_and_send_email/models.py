from pydantic import BaseModel, field_validator
from aloha_email.email import Email

class SendEmailQueueMessage(BaseModel):
    enrollment_id: str
    client_id: str
    correlation_id: str
    email: Email

    @field_validator("client_id", "correlation_id")
    @classmethod
    def must_be_non_empty_string(cls, v: str, info):
        if v is None:
            raise ValueError(f"{info.field_name} cannot be None")
        if not isinstance(v, str):
            raise ValueError(f"{info.field_name} must be a string")
        if not v.strip():
            raise ValueError(f"{info.field_name} cannot be empty")
        return v


class GenerateAndSendEmailMessage(BaseModel):
    correlation_id: str
    template_id: str
    enrollment_id: str
    client_id: str
    merge_fields: dict = {}

    from_address: dict | None = None
    reply_to_address: dict | None = None
    to_addresses: list[dict] = []
    cc_addresses: list[dict] = []
    bcc_addresses: list[dict] = []

    class Config:
        extra = "ignore"
