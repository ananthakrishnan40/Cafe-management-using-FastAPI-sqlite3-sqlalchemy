from fastapi import APIRouter, Request, Depends, HTTPException, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import RedirectResponse
from database import sessionLocal
from sqlalchemy.orm import Session
from typing import Annotated
from routers.auth import get_current_user, require_role
from models import Order, Menu, User

router = APIRouter(
    prefix='/cook',
    tags=['cook']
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


@router.get('/orders')
async def view_orders(request: Request, db: db_dependency, user: dict = Depends(require_role('cook', 'manager'))):
    # This endpoint is intended for staff/cooks.
    pending_orders = db.query(Order).filter(Order.status == 'pending').order_by(Order.created_at.desc()).all()
    view_data = []
    for order in pending_orders:
        menu_item = db.query(Menu).filter(Menu.id == order.menuId).first()
        customer = db.query(User).filter(User.id == order.userId).first()
        view_data.append({
            'order': order,
            'menu': menu_item,
            'customer': customer
        })

    return templates.TemplateResponse('cook.html', {'request': request, 'orders': view_data})


@router.post('/complete')
async def complete_order(db: db_dependency, user: dict = Depends(require_role('cook', 'manager')), order_id: int = Form(...)):
    order = db.query(Order).filter(Order.id == order_id, Order.status == 'pending').first()
    if not order:
        raise HTTPException(status_code=404, detail='Order not found')
    order.status = 'completed'
    db.commit()
    return RedirectResponse(url='/cook/orders', status_code=302)
