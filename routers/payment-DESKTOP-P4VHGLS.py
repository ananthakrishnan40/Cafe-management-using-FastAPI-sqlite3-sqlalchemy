from fastapi import APIRouter, Depends, HTTPException,Request
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from database import sessionLocal
from typing import Annotated,Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Menu, Order
from pydantic import BaseModel,Field
from routers.auth import get_current_user, require_role
from models import User,Cart
import ast
from datetime import datetime

templates = Jinja2Templates(directory="templates")

router = APIRouter(
    prefix='/payment',
    tags=['payment']
)

def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]

@router.get('/load_payment',status_code=200)
async def load_payment(db:db_dependency,user : user_dependency,request: Request):
    username = user['user_name']
    phone_no = user['user_phone']
    user_id = user['user_id']

    current_user = db.query(User).filter(User.id == user_id).first()
    if not current_user:
        raise HTTPException(status_code=401, detail="you are not logged in")

    cart_items = db.query(Cart).filter(Cart.userId == user_id).all()
    orders = []
    total_amount = 0

    for cart in cart_items:
        menu_item = db.query(Menu).filter(Menu.id == cart.menuId).first()
        if menu_item:
            menu_item.quantity = cart.quantity
            orders.append(menu_item)
            total_amount += menu_item.itemPrice * cart.quantity

    # Keep user total in sync with cart
    db.query(User).filter(User.id == user_id).update({'totalCost': total_amount})
    db.commit()

    return templates.TemplateResponse('payment.html',{
        'request': request,
        'orders': orders,
        'username': username,
        'userid': user_id,
        'userphone': phone_no,
        'total_amount': total_amount
    })


@router.get('/success')
async def payment_success(request: Request, user: user_dependency):
    username = user['user_name']
    summary_cookie = request.cookies.get('last_order') or '[]'
    try:
        summary = ast.literal_eval(summary_cookie)
        if not isinstance(summary, list):
            summary = []
    except Exception:
        summary = []

    response = templates.TemplateResponse('payment_success.html', {
        'request': request,
        'username': username,
        'summary': summary
    })
    response.delete_cookie('last_order')
    return response


@router.get('/all_payments')
async def all_payments(request: Request, db: db_dependency, user: dict = Depends(require_role('manager'))):
    # Get all orders with payment details
    orders = db.query(Order, Menu, User).join(Menu, Order.menuId == Menu.id).join(User, Order.userId == User.id).order_by(Order.created_at.desc()).all()
    
    # Calculate totals
    total_revenue = db.query(func.coalesce(func.sum(Order.price), 0)).scalar() or 0
    completed_orders = db.query(func.coalesce(func.count(Order.id), 0)).filter(Order.status == 'completed').scalar() or 0
    
    payment_details = []
    for order, menu, user_obj in orders:
        payment_details.append({
            'order_id': order.id,
            'customer_name': user_obj.userName,
            'item_name': menu.itemName,
            'quantity': order.quantity,
            'price': order.price,
            'status': order.status,
            'date': order.created_at.strftime('%Y-%m-%d %H:%M:%S') if order.created_at else 'N/A'
        })
    
    return templates.TemplateResponse('payment_details.html', {
        'request': request,
        'payments': payment_details,
        'total_revenue': total_revenue,
        'completed_orders': completed_orders
    })
