from pydantic import BaseModel


class ClearHistoryResponse(BaseModel):
    cleared: bool
    existed: bool
