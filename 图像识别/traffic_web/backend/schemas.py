from datetime import datetime
from typing import Optional

from pydantic import BaseModel


class UserRegister(BaseModel):
    username: str
    password: str


class UserLogin(BaseModel):
    username: str
    password: str


class UserResp(BaseModel):
    id: int
    username: str
    role: str
    is_active: int

    class Config:
        from_attributes = True


class RecordResp(BaseModel):
    id: int
    user_id: int
    img_base64: Optional[str]
    sign_name: str
    confidence: str
    model_mode: Optional[str] = None
    recognize_time: datetime

    class Config:
        from_attributes = True


class SignCreate(BaseModel):
    sign_name: str
    sign_code: str
    category: str = "其他"
    meaning: str = ""
    traffic_rule: str = ""
    rule_priority: str = "低"
    description: str = ""
    example_image: Optional[str] = None


class SignResp(SignCreate):
    id: int

    class Config:
        from_attributes = True


class DetectReq(BaseModel):
    img_base64: str
    mode: str = "finetune"
