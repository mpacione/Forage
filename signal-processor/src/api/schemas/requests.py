from pydantic import BaseModel


class CreateSignalRequest(BaseModel):
    url: str
