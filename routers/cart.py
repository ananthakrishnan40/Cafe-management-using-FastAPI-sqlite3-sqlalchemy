from fastapi import APIRouter,Request,Depends,HTTPException,Form
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from database import sessionLocal
from routers.auth import get_current_user
from typing import Annotated
from sqlalchemy.orm import Session
from models import Cart,Menu,User,Order

router = APIRouter(
    prefix='/cart',
    tags=['cart']
)


def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()


templates = Jinja2Templates(directory='templates')
db_dependency =  Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]


def _recalculate_user_total(db: Session, user_id: int) -> int:
    cart_items = db.query(Cart).filter(Cart.userId == user_id).all()
    total = 0
    for item in cart_items:
        menu_item = db.query(Menu).filter(Menu.id == item.menuId).first()
        if menu_item:
            total += menu_item.itemPrice * item.quantity
    db.query(User).filter(User.id == user_id).update({'totalCost': total})
    db.commit()
    return total


@router.post('/add_to_cart')
async def add_to_cart(user: user_dependency,  db: db_dependency, menuId : int = Form(...), quantity : int = Form(...)):
    if user.get('user_id', None) is None:
        raise HTTPException(status_code=401, detail='User not authenticated')

    if quantity < 1:
        # Treat 0 or negative as remove
        existing = db.query(Cart).filter(Cart.menuId == menuId, Cart.userId == user.get('user_id')).first()
        if existing:
            db.delete(existing)
            db.commit()
            _recalculate_user_total(db, user.get('user_id'))
            return JSONResponse({'message': 'Item removed from cart', 'success': True})
        return JSONResponse({'message': 'Nothing to remove', 'success': False})

    existing = db.query(Cart).filter(Cart.menuId == menuId, Cart.userId == user.get('user_id')).first()
    if existing:
        existing.quantity = quantity
        db.commit()
        _recalculate_user_total(db, user.get('user_id'))
        return JSONResponse({'message': 'Cart updated', 'success': True})

    db.add(Cart(userId=user.get('user_id'), menuId=menuId, quantity=quantity))
    db.commit()
    _recalculate_user_total(db, user.get('user_id'))
    return JSONResponse({'message': 'Item added to cart', 'success': True})


@router.post('/pushtodb')
async def finalize_payment(user: user_dependency, db: db_dependency):
    user_id = user.get('user_id')
    cart_items = db.query(Cart).filter(Cart.userId == user_id).all()
    if not cart_items:
        return RedirectResponse(url='/menu/load_menu', status_code=302)

    summary = []
    for cart_item in cart_items:
        menu_item = db.query(Menu).filter(Menu.id == cart_item.menuId).first()
        if not menu_item:
            continue
        total_price = menu_item.itemPrice * cart_item.quantity
        db.add(Order(
            userId=user_id,
            cartId=cart_item.id,
            menuId=menu_item.id,
            quantity=cart_item.quantity,
            price=total_price,
            status='pending'
        ))
        summary.append({'name': menu_item.itemName, 'quantity': cart_item.quantity, 'total': total_price})

    # Clear cart after payment
    for cart_item in cart_items:
        db.delete(cart_item)
    db.commit()
    db.query(User).filter(User.id == user_id).update({'totalCost': 0})
    db.commit()

    # Save summary to session cookie for display
    response = RedirectResponse(url='/payment/success', status_code=302)
    response.set_cookie(key='last_order', value=str(summary), max_age=60)
    return response








