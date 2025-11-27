from pydantic import BaseModel, EmailStr


class ItemDetail(BaseModel):
    name: str
    created_by: EmailStr
    priority: bool = True
