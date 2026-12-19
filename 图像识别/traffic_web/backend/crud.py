from sqlalchemy.orm import Session

from models import RecognizeRecord, TrafficSign, User
from schemas import SignCreate, UserRegister
from utils.auth import hash_pwd


# ---------- 用户 ----------
def create_user(db: Session, reg: UserRegister):
    db_user = User(username=reg.username, password=hash_pwd(reg.password), role="user")
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user


def get_user_by_name(db: Session, username: str):
    return db.query(User).filter(User.username == username).first()


def get_user_by_id(db: Session, uid: int):
    return db.query(User).filter(User.id == uid).first()


def get_all_users(db: Session):
    return db.query(User).all()


def update_user_status(db: Session, uid: int, active: int):
    u = db.query(User).filter(User.id == uid).first()
    if u:
        u.is_active = active
        db.commit()
        db.refresh(u)
    return u


# ---------- 识别记录 ----------
def create_record(db: Session, user_id: int, img_b64: str, sign_name: str, confidence: str, model_mode: str = "finetune"):
    rec = RecognizeRecord(
        user_id=user_id,
        img_base64=img_b64,
        sign_name=sign_name,
        confidence=confidence,
        model_mode=model_mode,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return rec


def get_my_records(db: Session, user_id: int):
    return (
        db.query(RecognizeRecord)
        .filter(RecognizeRecord.user_id == user_id)
        .order_by(RecognizeRecord.recognize_time.desc())
        .all()
    )


def get_all_records(db: Session):
    return db.query(RecognizeRecord).order_by(RecognizeRecord.recognize_time.desc()).all()


def del_record(db: Session, rid: int):
    r = db.query(RecognizeRecord).filter(RecognizeRecord.id == rid).first()
    if r:
        db.delete(r)
        db.commit()
    return r


# ---------- 路牌知识库 ----------
def create_sign(db: Session, s: SignCreate):
    obj = TrafficSign(**s.model_dump())
    db.add(obj)
    db.commit()
    db.refresh(obj)
    return obj


def get_all_signs(db: Session):
    return db.query(TrafficSign).all()


def find_sign_by_name(db: Session, sign_name: str):
    """按识别标签精确匹配路牌释义"""
    return db.query(TrafficSign).filter(TrafficSign.sign_name == sign_name).first()


def update_sign(db: Session, sid: int, s: SignCreate):
    obj = db.query(TrafficSign).filter(TrafficSign.id == sid).first()
    if obj:
        obj.sign_name = s.sign_name
        obj.sign_code = s.sign_code
        obj.category = s.category
        obj.meaning = s.meaning
        obj.traffic_rule = s.traffic_rule
        obj.rule_priority = s.rule_priority
        obj.description = s.description
        obj.example_image = s.example_image
        db.commit()
        db.refresh(obj)
    return obj


def del_sign(db: Session, sid: int):
    obj = db.query(TrafficSign).filter(TrafficSign.id == sid).first()
    if obj:
        db.delete(obj)
        db.commit()
    return obj
