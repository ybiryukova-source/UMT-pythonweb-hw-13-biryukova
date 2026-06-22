import os
import json  
from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, status, Request, UploadFile, File
from sqlalchemy.orm import Session
from jose import jwt, JWTError  
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from fastapi.security import OAuth2PasswordBearer
from dotenv import load_dotenv
import cloudinary
import cloudinary.uploader

from auth import create_access_token, pwd_context
from db import engine, get_db
from models import Base, User    
from redis_client import redis_client  
from schemas import (
    ContactCreate,
    ContactUpdate,
    ContactResponse,
    UserCreate,
    UserResponse,
    Token,
    ResetPasswordRequest,     
    ResetPasswordConfirm      
)
from crud import (
    create_contact,
    get_contacts,
    get_contact,
    update_contact,
    delete_contact,
    search_contacts,
    upcoming_birthdays,
    create_user,
    authenticate_user
)

load_dotenv()

SECRET_KEY = os.getenv("SECRET_KEY")
ALGORITHM = os.getenv("ALGORITHM")

cloudinary.config(
    cloud_name=os.getenv("CLOUDINARY_NAME"),
    api_key=os.getenv("CLOUDINARY_API_KEY"),
    api_secret=os.getenv("CLOUDINARY_API_SECRET"),
    secure=True
)

limiter = Limiter(key_func=get_remote_address)

app = FastAPI()

app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/login")

@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


def get_current_user(token: str = Depends(oauth2_scheme), db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise HTTPException(status_code=401, detail="Invalid token")
        
        cache_key = f"user:{user_id}"
        cached_user = redis_client.get(cache_key)

        if cached_user:
            user_data = json.loads(cached_user)
            return User(
                id=user_data["id"],
                email=user_data["email"],
                avatar=user_data["avatar"],
                confirmed=user_data["confirmed"],
                role=user_data["role"]
            )

        user = db.query(User).filter(User.id == int(user_id)).first()

        if user:
            redis_client.setex(
                cache_key,
                3600,
                json.dumps({
                    "id": user.id,
                    "email": user.email,
                    "avatar": user.avatar,
                    "confirmed": user.confirmed,
                    "role": user.role
                })
            )
        
        if user is None:
            raise HTTPException(status_code=401, detail="User not found")
        return user
    except (JWTError, ValueError):
        raise HTTPException(status_code=401, detail="Invalid token")

def admin_required(
    current_user=Depends(get_current_user)
):
    if current_user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return current_user


@app.get("/")
def root():
    return {"message": "Contacts API is running"}


@app.post("/auth/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def signup(user: UserCreate, db: Session = Depends(get_db)):
    new_user = create_user(db, user)
    if not new_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, 
            detail="User already exists"
        )
    
    verification_token = jwt.encode(
        {"sub": new_user.email, "exp": datetime.utcnow() + timedelta(days=2), "scope": "email_verification"},
        SECRET_KEY, algorithm=ALGORITHM
    )
    print(f"\n--- VERIFICATION LINK FOR {new_user.email} ---")
    print(f"http://127.0.0.1:8000/auth/confirmed_email/{verification_token}")
    print("-------------------------------------------\n")
    
    return new_user


@app.post("/auth/login", response_model=Token)
def login(user: UserCreate, db: Session = Depends(get_db)):
    db_user = authenticate_user(db, user.email, user.password)
    if not db_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, 
            detail="Invalid credentials"
        )
    
    if not db_user.confirmed:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Email not confirmed. Please verify your email first."
        )

    token = create_access_token({"sub": str(db_user.id)})
    return {"access_token": token, "token_type": "bearer"}


@app.get("/auth/confirmed_email/{token}")
def confirmed_email(token: str, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("scope") != "email_verification":
            raise HTTPException(status_code=400, detail="Invalid token scope")
        
        email = payload.get("sub")
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        if user.confirmed:
            return {"message": "Email already confirmed"}
        
        user.confirmed = True
        db.commit()
        return {"message": "Email successfully confirmed ✅"}
    except JWTError:
        raise HTTPException(status_code=400, detail="Token expired or invalid")

@app.post("/auth/request-password-reset")
def request_password_reset(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == data.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    
    reset_token = jwt.encode(
        {
            "sub": user.email,
            "scope": "password_reset",
            "exp": datetime.utcnow() + timedelta(minutes=30)
        },
        SECRET_KEY,
        algorithm=ALGORITHM
    )
    
    print(reset_token)  
    return {"message": "Password reset token generated successfully. Check console."}

@app.post("/auth/reset-password")
def reset_password(data: ResetPasswordConfirm, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(data.token, SECRET_KEY, algorithms=[ALGORITHM])
        if payload.get("scope") != "password_reset":
            raise HTTPException(status_code=400, detail="Invalid token scope")
        
        email = payload.get("sub")
        user = db.query(User).filter(User.email == email).first()
        if not user:
            raise HTTPException(status_code=404, detail="User not found")
        
        user.password = pwd_context.hash(data.new_password)
        db.commit()
        
        redis_client.delete(f"user:{user.id}")
        
        return {"message": "Password updated successfully ✅"}
    except JWTError:
        raise HTTPException(status_code=400, detail="Token expired or invalid")

@app.patch("/admin/default-avatar")
def change_default_avatar(
    avatar_url: str,
    admin=Depends(admin_required)
):
    return {"message": "Default avatar updated successfully", "url": avatar_url}


@app.get("/users/me", response_model=UserResponse)
@limiter.limit("5/minute")
def me(request: Request, user = Depends(get_current_user)):
    return user


@app.patch("/users/avatar", response_model=UserResponse)
def update_avatar(file: UploadFile = File(...), db: Session = Depends(get_db), user = Depends(get_current_user)):
    try:
        upload_result = cloudinary.uploader.upload(
            file.file, 
            folder="avatars", 
            public_id=f"user_{user.id}"
        )
        avatar_url = upload_result.get("secure_url")
        
        user.avatar = avatar_url
        db.commit()
        db.refresh(user)
        return user
    except Exception:
        raise HTTPException(status_code=500, detail="Failed to upload avatar to Cloudinary")


@app.post("/contacts", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
def create_new_contact(contact: ContactCreate, db: Session = Depends(get_db), user = Depends(get_current_user)):
    return create_contact(db, contact, user.id)


@app.get("/contacts", response_model=list[ContactResponse])
def read_contacts(db: Session = Depends(get_db), user = Depends(get_current_user)):
    return get_contacts(db, user.id)


@app.get("/contacts/{contact_id}", response_model=ContactResponse)
def read_contact(contact_id: int, db: Session = Depends(get_db), user = Depends(get_current_user)):
    contact = get_contact(db, contact_id, user.id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@app.put("/contacts/{contact_id}", response_model=ContactResponse)
def edit_contact(contact_id: int, contact_data: ContactUpdate, db: Session = Depends(get_db), user = Depends(get_current_user)):
    contact = update_contact(db, contact_id, contact_data, user.id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@app.delete("/contacts/{contact_id}", response_model=ContactResponse)
def remove_contact(contact_id: int, db: Session = Depends(get_db), user = Depends(get_current_user)):
    contact = delete_contact(db, contact_id, user.id)
    if not contact:
        raise HTTPException(status_code=404, detail="Contact not found")
    return contact


@app.get("/contacts/search/", response_model=list[ContactResponse])
def search(first_name: str | None = None, last_name: str | None = None, email: str | None = None, db: Session = Depends(get_db), user = Depends(get_current_user)):
    return search_contacts(db, user.id, first_name, last_name, email)


@app.get("/contacts/birthdays/", response_model=list[ContactResponse])
def get_birthdays(db: Session = Depends(get_db), user = Depends(get_current_user)):
    return upcoming_birthdays(db, user.id)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8000)