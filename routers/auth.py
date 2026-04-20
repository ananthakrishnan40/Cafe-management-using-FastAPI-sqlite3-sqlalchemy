from typing import Annotated, Optional
from fastapi import APIRouter,Depends,HTTPException,Request,Form
from fastapi.responses import RedirectResponse,HTMLResponse
from sqlalchemy.orm import Session
from database import sessionLocal
from models import User
from fastapi.responses import HTMLResponse
from pydantic import BaseModel,Field
from jose import jwt, JWTError
from datetime import timedelta,datetime,timezone



SECRET_KEY = '706e2c7b4ad09aadcf0c4e66e9adc9b6cf1cf80cdd507efa91fd527420de15ff'
ALGORITHM = 'HS256'



def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()


router = APIRouter(
    prefix='/auth',
    tags=['auth']
)

#dependency###############################################

db_dependency = Annotated[Session, Depends(get_db)]

#functions#################################################
def create_acess_token(username: str, userid: int, user_phone: str, role: str, exp_time : timedelta):
    encode = {'sub': username, 'id': userid, 'phone': user_phone, 'role': role}
    expire = datetime.now(timezone.utc) + exp_time
    encode.update({'exp': expire})
    jwt_token = jwt.encode(encode, SECRET_KEY, ALGORITHM)
    return jwt_token

def get_current_user(request : Request):
    token = request.cookies.get('access_token')
    if not token:
        raise HTTPException(status_code=401, detail='not auth error auth 47')
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return {
            'user_name': payload.get('sub'),
            'user_id': payload.get('id'),
            'user_phone': payload.get('phone'),
            'user_role': payload.get('role', 'customer')
        }
    except JWTError:
        raise HTTPException(status_code=401, detail='not auth error auth 56')



    '''
    user_name: str = payload.get('sub')
    user_id : str = payload.get('id')
    user_phone: str = payload.get('phone')
    return {'user_name':user_name,'user_id':user_id,'user_phone':user_phone}
'''
#classes #####################################################
class token(BaseModel):
    access_token: str
    token_type:str


def require_role(*allowed_roles: str):
    def dependency(user: dict = Depends(get_current_user)):
        if user.get('user_role') not in allowed_roles:
            raise HTTPException(status_code=403, detail='forbidden')
        return user
    return dependency

class create_user_request(BaseModel):
    userName :str = Field(min_length=1,max_length= 10)
    phoneNumber :str = Field(min_length=10,max_length= 10)
    totalCost : Optional[int] = Field(default=0)
    role: Optional[str] = Field(default='customer')




#end-points###################################################

@router.post('/login_for_token')
async def login_for_access_token(db : db_dependency, userphone: str = Form(...), role: str = Form('customer')):
    # Use only phone number for login; generate a default username from phone digits.
    username = f"User{userphone[-4:]}" if len(userphone) >= 4 else f"User{userphone}"

    existing_user = db.query(User).filter(User.phoneNumber == userphone).first()
    if existing_user:
        update_required = False
        if existing_user.userName != username:
            existing_user.userName = username
            update_required = True
        if existing_user.role != role:
            existing_user.role = role
            update_required = True
        if update_required:
            db.commit()
        user = existing_user
    else:
        user = User(userName=username, phoneNumber=userphone, totalCost=0, role=role)
        db.add(user)
        db.commit()
        db.refresh(user)

    token_str = create_acess_token(user.userName, user.id, user.phoneNumber, user.role, timedelta(minutes=30))

    # Redirect based on role so users land on the page that matches their responsibilities.
    if user.role == 'cook':
        redirect_url = '/cook/orders'
    elif user.role == 'manager':
        redirect_url = '/menu/manage'
    else:
        redirect_url = '/menu/load_menu'

    response = RedirectResponse(url=redirect_url, status_code=302)
    response.set_cookie(key="access_token", value=token_str, httponly=True)
    return response


