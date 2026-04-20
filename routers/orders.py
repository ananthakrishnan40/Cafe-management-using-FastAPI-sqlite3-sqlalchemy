from fastapi import APIRouter, Depends, Request, HTTPException
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session
from database import sessionLocal
from routers.auth import get_current_user
from models import Order, Menu, User
from typing import Annotated

router = APIRouter(
    prefix='',
    tags=['orders']
)

def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()

templates = Jinja2Templates(directory='templates')
db_dependency = Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]

@router.post('/cancel/{order_id}')
async def cancel_order(order_id: int, user: user_dependency, db: db_dependency):
    order = db.query(Order).filter(Order.id == order_id, Order.userId == user.get('user_id')).first()
    if not order:
        raise HTTPException(status_code=404, detail='Order not found')
    if order.status != 'pending':
        raise HTTPException(status_code=400, detail='Order cannot be canceled')
    
    # Update user total
    user_obj = db.query(User).filter(User.id == user.get('user_id')).first()
    if user_obj:
        user_obj.totalCost = max(0, user_obj.totalCost - order.price)
    
    # Mark order as canceled
    order.status = 'canceled'
    db.commit()
    
    return {'message': 'Order canceled successfully'}