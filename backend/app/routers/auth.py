from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..auth import create_access_token, get_current_user, hash_password, verify_password
from ..database import get_db
from ..models import User
from ..schemas import ChangePasswordRequest, LoginRequest, LoginResponse, UserBrief
from ..settings import expose_demo_passwords, get_seed_password

router = APIRouter(prefix="/api/auth", tags=["认证"])


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.username == payload.username.strip()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="账号或密码错误",
        )
    token = create_access_token(user)
    return LoginResponse(access_token=token, user=UserBrief.model_validate(user))


@router.get("/me", response_model=UserBrief)
def get_me(current_user: User = Depends(get_current_user)):
    return UserBrief.model_validate(current_user)


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.old_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="原密码不正确")
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    return {"message": "密码修改成功"}


@router.get("/demo-accounts")
def demo_accounts(db: Session = Depends(get_db)):
    preferred = ["admin", "T1001", "T1002", "T1003", "20230101", "20230107"]
    users = db.query(User).filter(User.username.in_(preferred)).all()
    order_map = {u: idx for idx, u in enumerate(preferred)}
    users.sort(key=lambda x: order_map.get(x.username, 999))
    expose_pw = expose_demo_passwords()
    return {
        "default_password": get_seed_password("default") if expose_pw else "",
        "password_hint": "点击账号自动填充演示密码" if expose_pw else "演示环境已启用独立角色强密码，请向管理员或部署配置获取",
        "accounts": [
            {
                "username": u.username,
                "name": u.name,
                "role": u.role,
                "title": u.title,
                "class_name": u.class_name,
            }
            for u in users
        ],
    }
