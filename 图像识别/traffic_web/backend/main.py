import base64
import binascii
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.orm import Session

import crud
import models
import schemas
from database import SessionLocal, engine, get_db
from utils.auth import (
    create_access_token,
    get_admin_user,
    get_current_user,
    hash_pwd,
    verify_pwd,
)
from utils.predict import predict_base64
from model import MODEL_MODES


def migrate_schema():
    """为已存在的 SQLite 数据库补齐新增字段"""
    with engine.begin() as conn:
        columns = {row[1] for row in conn.execute(text("PRAGMA table_info(recognize_records)"))}
        if "model_mode" not in columns:
            conn.execute(text(
                "ALTER TABLE recognize_records ADD COLUMN model_mode VARCHAR(20) DEFAULT 'finetune'"
            ))
            conn.execute(text(
                "UPDATE recognize_records SET model_mode = 'finetune' WHERE model_mode IS NULL"
            ))
            print("数据库迁移完成：recognize_records 新增 model_mode 字段")

        sign_columns = {row[1] for row in conn.execute(text("PRAGMA table_info(traffic_signs)"))}
        if "example_image" not in sign_columns:
            conn.execute(text("ALTER TABLE traffic_signs ADD COLUMN example_image TEXT"))
            print("数据库迁移完成：traffic_signs 新增 example_image 字段")

        for col, ddl in [
            ("category", "ALTER TABLE traffic_signs ADD COLUMN category VARCHAR(20) DEFAULT '其他'"),
            ("meaning", "ALTER TABLE traffic_signs ADD COLUMN meaning TEXT"),
            ("traffic_rule", "ALTER TABLE traffic_signs ADD COLUMN traffic_rule TEXT"),
            ("rule_priority", "ALTER TABLE traffic_signs ADD COLUMN rule_priority VARCHAR(20) DEFAULT '低'"),
        ]:
            if col not in sign_columns:
                conn.execute(text(ddl))
                print(f"数据库迁移完成：traffic_signs 新增 {col} 字段")


# 预置 6 类路牌释义，与 class_names 严格对应
DEFAULT_SIGNS = [
    {
        "sign_name": "限速50",
        "sign_code": "GB 5-30",
        "category": "禁令",
        "meaning": "机动车行驶速度不得超过 50 公里/小时",
        "traffic_rule": "1. 遇有限速标志路段，驾驶员必须严格遵守限速规定；\n"
                        "2. 限速路段通常位于城镇区域、事故多发地段或道路施工区域；\n"
                        "3. 超速 10% 以内警告，超速 20% 以上罚款并扣分；\n"
                        "4. 通过学校、医院等特殊区域时，应主动减速至更低速度。",
        "rule_priority": "高",
    },
    {
        "sign_name": "禁止通行",
        "sign_code": "GB 5-1",
        "category": "禁令",
        "meaning": "该路段禁止任何车辆和行人进入",
        "traffic_rule": "1. 红色圆形带横杠，属最高级别禁令标志；\n"
                        "2. 多见于单向道路出口、封闭施工路段、军事管理区等；\n"
                        "3. 违反禁令强行进入，记 12 分并可处拘留；\n"
                        "4. 如遇前方有此标志，应立即掉头或绕行。",
        "rule_priority": "高",
    },
    {
        "sign_name": "直行",
        "sign_code": "GB 4-1",
        "category": "指示",
        "meaning": "车辆必须沿箭头方向直行",
        "traffic_rule": "1. 指示标志为蓝底白色图形，具有法定约束力；\n"
                        "2. 在直行路段不得随意变道、超车或掉头；\n"
                        "3. 直行通过路口时，应减速瞭望，避让行人和非机动车辆；\n"
                        "4. 若需转弯，必须提前进入对应车道。",
        "rule_priority": "中",
    },
    {
        "sign_name": "左转",
        "sign_code": "GB 4-2",
        "category": "指示",
        "meaning": "车辆必须向左转行驶",
        "traffic_rule": "1. 左转弯前应提前开启左转向灯并变更至左侧车道；\n"
                        "2. 在有左转待转区的路口，需等待左转信号灯；\n"
                        "3. 左转弯车辆须避让直行车辆和行人；\n"
                        "4. 严禁在设有禁止左转标志的地点转弯。",
        "rule_priority": "中",
    },
    {
        "sign_name": "注意行人",
        "sign_code": "GB 2-20",
        "category": "警告",
        "meaning": "前方路段行人密集，请注意减速避让",
        "traffic_rule": "1. 黄底黑色图案，属警告标志，提醒驾驶员提高警惕；\n"
                        "2. 常见于学校门口、人行横道前、居民区出入口；\n"
                        "3. 通过时车速不得超过 30 km/h，并随时准备停车避让；\n"
                        "4. 遇有行人正在通过，必须停车让行。",
        "rule_priority": "高",
    },
    {
        "sign_name": "其他物体",
        "sign_code": "—",
        "category": "其他",
        "meaning": "检测到的不是标准交通标志，可能为车辆、广告牌或自然景物",
        "traffic_rule": "1. 保持安全车速，注意观察路面动态；\n"
                        "2. 若遇前方有障碍物，应提前减速并安全避让；\n"
                        "3. 雨天、雾天等恶劣天气下，视距缩短，须更加谨慎；\n"
                        "4. 系统无法识别时请人工确认，切勿盲目相信识别结果。",
        "rule_priority": "低",
    },
]


def ensure_default_signs(db):
    """启动时若 traffic_signs 缺少某类预置路牌，则自动补齐"""
    existing_names = {row[0] for row in db.query(models.TrafficSign.sign_name).all()}
    for d in DEFAULT_SIGNS:
        if d["sign_name"] not in existing_names:
            db.add(models.TrafficSign(**d))
    db.commit()



@asynccontextmanager
async def lifespan(app: FastAPI):
    # 建表 + 迁移旧库 + 初始化管理员账号 admin / 123456
    models.Base.metadata.create_all(bind=engine)
    migrate_schema()
    db = SessionLocal()
    try:
        if not crud.get_user_by_name(db, "admin"):
            db.add(models.User(username="admin", password=hash_pwd("123456"), role="admin"))
            db.commit()
            print("管理员账号创建成功 admin:123456")
        ensure_default_signs(db)
        print(f"路牌知识库已就绪，共 {db.query(models.TrafficSign).count()} 条")
    finally:
        db.close()
    yield


app = FastAPI(title="交通路牌识别系统", version="1.0", lifespan=lifespan)

# 跨域（Vite 开发服务器）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
def root():
    return {"msg": "交通路牌识别系统 API", "docs": "/docs"}


# ========= 公开接口 =========
# 同时保留 /api 前缀，方便前端统一通过 Vite 的 /api 代理访问
@app.post("/register", response_model=schemas.UserResp)
@app.post("/api/register", response_model=schemas.UserResp)
def register(item: schemas.UserRegister, db: Session = Depends(get_db)):
    if crud.get_user_by_name(db, item.username):
        raise HTTPException(status_code=400, detail="用户名已存在")
    return crud.create_user(db, item)


@app.post("/login")
@app.post("/api/login")
def login(item: schemas.UserLogin, db: Session = Depends(get_db)):
    u = crud.get_user_by_name(db, item.username)
    if not u or not verify_pwd(item.password, u.password):
        raise HTTPException(status_code=401, detail="账号密码错误")
    if u.is_active == 0:
        raise HTTPException(status_code=403, detail="账号已被禁用")
    token = create_access_token({"sub": str(u.id), "role": u.role})
    return {
        "access_token": token,
        "token_type": "bearer",
        "role": u.role,
        "uid": u.id,
        "username": u.username,
    }


# ========= 用户接口（登录才可访问） =========
@app.post("/api/detect")
def detect(
    req: schemas.DetectReq,
    db: Session = Depends(get_db),
    cur_user=Depends(get_current_user),
):
    try:
        base64.b64decode(req.img_base64.split(",")[-1])
    except (binascii.Error, ValueError):
        raise HTTPException(status_code=400, detail="图片 base64 数据无效")

    if req.mode not in MODEL_MODES:
        raise HTTPException(status_code=400, detail=f"不支持的模型模式：{req.mode}")

    try:
        sign_name, conf, probabilities = predict_base64(req.img_base64, req.mode)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"识别失败：{exc}")

    rec = crud.create_record(db, cur_user.id, req.img_base64, sign_name, conf, req.mode)

    # 匹配路牌知识库释义
    sign_obj = crud.find_sign_by_name(db, sign_name)
    sign_info = None
    if sign_obj:
        sign_info = {
            "sign_name": sign_obj.sign_name,
            "sign_code": sign_obj.sign_code,
            "category": sign_obj.category,
            "meaning": sign_obj.meaning,
            "traffic_rule": sign_obj.traffic_rule,
            "rule_priority": sign_obj.rule_priority,
        }

    return {
        "record_id": rec.id,
        "sign_name": sign_name,
        "confidence": conf,
        "mode": req.mode,
        "probabilities": probabilities,
        "sign_info": sign_info,
    }


@app.get("/api/my_records", response_model=list[schemas.RecordResp])
def my_records(db: Session = Depends(get_db), cur_user=Depends(get_current_user)):
    return crud.get_my_records(db, cur_user.id)


@app.delete("/api/my_records/{rid}")
def del_my_record(
    rid: int,
    db: Session = Depends(get_db),
    cur_user=Depends(get_current_user),
):
    obj = next((r for r in crud.get_my_records(db, cur_user.id) if r.id == rid), None)
    if not obj:
        raise HTTPException(status_code=404, detail="记录不存在")
    crud.del_record(db, rid)
    return {"msg": "删除成功"}


# ========= 管理员接口 =========
@app.get(
    "/api/admin/users",
    response_model=list[schemas.UserResp],
    dependencies=[Depends(get_admin_user)],
)
def list_users(db: Session = Depends(get_db)):
    return crud.get_all_users(db)


@app.put("/api/admin/users/{uid}", dependencies=[Depends(get_admin_user)])
def change_user_status(uid: int, active: int, db: Session = Depends(get_db)):
    user = crud.update_user_status(db, uid, active)
    if user is None:
        raise HTTPException(status_code=404, detail="用户不存在")
    return {"msg": "修改成功", "is_active": user.is_active}


@app.get(
    "/api/admin/records",
    response_model=list[schemas.RecordResp],
    dependencies=[Depends(get_admin_user)],
)
def list_all_records(db: Session = Depends(get_db)):
    return crud.get_all_records(db)


@app.delete("/api/admin/records/{rid}", dependencies=[Depends(get_admin_user)])
def admin_del_record(rid: int, db: Session = Depends(get_db)):
    if crud.del_record(db, rid) is None:
        raise HTTPException(status_code=404, detail="记录不存在")
    return {"msg": "删除成功"}


@app.post(
    "/api/admin/sign",
    response_model=schemas.SignResp,
    dependencies=[Depends(get_admin_user)],
)
def add_sign(s: schemas.SignCreate, db: Session = Depends(get_db)):
    return crud.create_sign(db, s)


@app.get(
    "/api/admin/signs",
    response_model=list[schemas.SignResp],
    dependencies=[Depends(get_admin_user)],
)
def list_signs(db: Session = Depends(get_db)):
    return crud.get_all_signs(db)


@app.put(
    "/api/admin/signs/{sid}",
    response_model=schemas.SignResp,
    dependencies=[Depends(get_admin_user)],
)
def edit_sign(sid: int, s: schemas.SignCreate, db: Session = Depends(get_db)):
    obj = crud.update_sign(db, sid, s)
    if obj is None:
        raise HTTPException(status_code=404, detail="路牌不存在")
    return obj


@app.delete("/api/admin/signs/{sid}", dependencies=[Depends(get_admin_user)])
def del_sign(sid: int, db: Session = Depends(get_db)):
    if crud.del_sign(db, sid) is None:
        raise HTTPException(status_code=404, detail="路牌不存在")
    return {"msg": "删除成功"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)
