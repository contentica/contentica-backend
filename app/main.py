from fastapi import FastAPI, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from pydantic import BaseModel, EmailStr
from passlib.context import CryptContext
from jose import jwt, JWTError
from datetime import datetime, timedelta

app = FastAPI()
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")

SECRET_KEY = "dev-secret"
ALGORITHM = "HS256"

# временное хранилище
users_db = {}

class RegisterRequest(BaseModel):
    email: EmailStr
    username: str
    password: str

class UserOut(BaseModel):
    id: int
    email: str
    username: str

def create_token(user_id: int) -> str:
    payload = {"sub": str(user_id), "exp": datetime.utcnow() + timedelta(hours=24)}
    return jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)

@app.post("/auth/register", response_model=UserOut, status_code=201)
def register(data: RegisterRequest):
    if data.email in users_db:
        raise HTTPException(400, "Email уже занят")
    if len(data.password) < 6:
        raise HTTPException(400, "Пароль слишком короткий")
    user_id = len(users_db) + 1
    users_db[data.email] = {
        "id": user_id,
        "email": data.email,
        "username": data.username,
        "password_hash": pwd_context.hash(data.password),
    }
    return {"id": user_id, "email": data.email, "username": data.username}

@app.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    user = users_db.get(form.username)
    if not user or not pwd_context.verify(form.password, user["password_hash"]):
        raise HTTPException(401, "Неверный email или пароль")
    return {"access_token": create_token(user["id"]), "token_type": "bearer"}

@app.get("/users/me", response_model=UserOut)
def me(token: str = Depends(oauth2_scheme)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = int(payload["sub"])
    except JWTError:
        raise HTTPException(401, "Неверный токен")
    for u in users_db.values():
        if u["id"] == user_id:
            return {"id": u["id"], "email": u["email"], "username": u["username"]}
    raise HTTPException(404, "Пользователь не найден")