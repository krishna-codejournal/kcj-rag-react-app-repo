from pydantic import BaseModel

class File(BaseModel):
    content: str
    path: str
    extension: str
    