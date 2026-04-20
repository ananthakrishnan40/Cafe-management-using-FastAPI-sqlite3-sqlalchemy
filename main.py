from starlette.templating import Jinja2Templates
from fastapi import FastAPI,Request,Depends
from fastapi.responses import RedirectResponse
import uvicorn
from database import engine
import models
from routers import auth,menu,cart,payment,cook,orders
from fastapi.staticfiles import StaticFiles
from typing import Annotated
from routers.auth import get_current_user
from database import sessionLocal
from sqlalchemy.orm import Session
from sqlalchemy import text
from models import Order, Menu, User
from fastapi import HTTPException
from fastapi import HTTPException
def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()




templates = Jinja2Templates(directory="templates")
db_dependency = Annotated[Session, Depends(get_db)]

app = FastAPI()

app.include_router(auth.router)
app.include_router(menu.router)
app.include_router(cart.router)
app.include_router(payment.router)

app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get('/')
async def redirect(request: Request):
    return templates.TemplateResponse('signin.html',{'request':request})





@app.get('/orders/history')
async def order_history(request: Request, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    user_id = user.get('user_id')
    orders_query = db.query(Order).filter(Order.userId == user_id).order_by(Order.created_at.desc()).all()
    
    history = []
    for order in orders_query:
        menu_item = db.query(Menu).filter(Menu.id == order.menuId).first()
        history.append({
            'id': order.id,
            'menuName': menu_item.itemName if menu_item else 'Unknown',
            'quantity': order.quantity,
            'price': order.price,
            'status': order.status,
            'created_at': order.created_at.strftime('%Y-%m-%d %H:%M:%S') if order.created_at else 'N/A'
        })
    
    return templates.TemplateResponse('order_history.html', {'request': request, 'orders': history})

@app.post('/orders/cancel/{order_id}')
async def cancel_order(order_id: int, user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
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

models.base.metadata.create_all(engine)

# Ensure new columns exist in orders table (SQLite allows adding columns if missing).
with engine.connect() as conn:
    existing = [row[1] for row in conn.execute(text("PRAGMA table_info(orders);")).fetchall()]
    if 'menuId' not in existing:
        conn.execute(text("ALTER TABLE orders ADD COLUMN menuId INTEGER;"))
    
    # Check menus table and add missing columns
    menu_columns = [row[1] for row in conn.execute(text("PRAGMA table_info(menus);")).fetchall()]
    if 'imageBase64' not in menu_columns:
        if 'imageUrl' in menu_columns:
            # Rename column if old name exists
            conn.execute(text("ALTER TABLE menus RENAME COLUMN imageUrl TO imageBase64;"))
        else:
            # Add column if neither exists
            conn.execute(text("ALTER TABLE menus ADD COLUMN imageBase64 TEXT;"))
    if 'imageMimeType' not in menu_columns:
        conn.execute(text("ALTER TABLE menus ADD COLUMN imageMimeType TEXT;"))
    if 'quantity' not in existing:
        conn.execute(text("ALTER TABLE orders ADD COLUMN quantity INTEGER;"))
    if 'created_at' not in existing:
        conn.execute(text("ALTER TABLE orders ADD COLUMN created_at DATETIME;"))

# Ensure user role column exists.
with engine.connect() as conn:
    existing_users = [row[1] for row in conn.execute(text("PRAGMA table_info(users);")).fetchall()]
    if 'role' not in existing_users:
        conn.execute(text("ALTER TABLE users ADD COLUMN role TEXT DEFAULT 'customer';"))

app.include_router(cook.router)




