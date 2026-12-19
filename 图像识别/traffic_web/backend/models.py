from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, SmallInteger, String, Text

from database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, autoincrement=True)
    username = Column(String(50), unique=True, nullable=False)
    password = Column(String(255), nullable=False)
    role = Column(String(20), default="user")  # user / admin
    is_active = Column(SmallInteger, default=1)
    create_time = Column(DateTime, default=datetime.now)


class RecognizeRecord(Base):
    __tablename__ = "recognize_records"

    id = Column(Integer, primary_key=True, autoincrement=True)
    user_id = Column(Integer)
    img_base64 = Column(Text)
    sign_name = Column(String(100))
    confidence = Column(String(50))
    model_mode = Column(String(20), default="finetune")
    recognize_time = Column(DateTime, default=datetime.now)


class TrafficSign(Base):
    __tablename__ = "traffic_signs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    sign_name = Column(String(100))           # 识别标签，需与 class_names 一致
    sign_code = Column(String(50))             # GB 编号 / 自定义编号
    category = Column(String(20))              # 警告 / 指示 / 禁令 / 其他
    meaning = Column(Text)                     # 路牌含义（一句话）
    traffic_rule = Column(Text)                # 交通规则细则
    rule_priority = Column(String(20))         # 高 / 中 / 低
    description = Column(Text)                 # 预留扩展描述
    example_image = Column(Text)               # 示例图 base64 / URL
