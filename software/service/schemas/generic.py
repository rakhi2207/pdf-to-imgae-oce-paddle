from pydantic import BaseModel
from typing import TypeVar, Generic


T = TypeVar('T')

class SuccessResponse(BaseModel, Generic[T]):
    success: bool = True
    message: str = 'Request successful'
    data: T


class ErrorResponse(BaseModel):
    success: bool = False
    message: str = 'Request failed'
    error: str