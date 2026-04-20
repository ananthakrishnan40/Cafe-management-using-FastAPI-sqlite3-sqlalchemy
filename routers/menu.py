from fastapi import APIRouter, Depends, HTTPException,Request, UploadFile, File, Form
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from database import sessionLocal
from typing import Annotated,Optional
from sqlalchemy.orm import Session
from sqlalchemy import func
from models import Menu, Order
from pydantic import BaseModel,Field, ValidationError
from routers.auth import get_current_user, require_role
import base64
from datetime import datetime

templates = Jinja2Templates(directory="templates")

router = APIRouter(
    prefix='/menu',
    tags=['menu']
)

def get_db():
    db = sessionLocal()
    try:
        yield db
    finally:
        db.close()


db_dependency = Annotated[Session, Depends(get_db)]
user_dependency = Annotated[dict, Depends(get_current_user)]

class menuRequest(BaseModel):
    itemName : str = Field(min_length=1)
    itemPrice : int = Field(gt=0)
    itemDescription : str = Field(min_length=1)



@router.get('/')
async def root():
    return RedirectResponse(url='/menu/load_menu', status_code=302)


@router.get('/manage')
async def manage_menu(request: Request, db: db_dependency, user: dict = Depends(require_role('manager'))):
    items = list(db.query(Menu).all())

    # Monthly totals (exclude canceled orders)
    now = datetime.utcnow()
    current_month_start = datetime(now.year, now.month, 1)
    if now.month == 12:
        next_month_start = datetime(now.year + 1, 1, 1)
    else:
        next_month_start = datetime(now.year, now.month + 1, 1)

    if now.month == 1:
        prev_month_start = datetime(now.year - 1, 12, 1)
    else:
        prev_month_start = datetime(now.year, now.month - 1, 1)
    prev_month_end = current_month_start

    current_total = db.query(func.coalesce(func.sum(Order.price), 0)).filter(Order.status != 'canceled', Order.created_at >= current_month_start, Order.created_at < next_month_start).scalar() or 0
    prev_total = db.query(func.coalesce(func.sum(Order.price), 0)).filter(Order.status != 'canceled', Order.created_at >= prev_month_start, Order.created_at < prev_month_end).scalar() or 0

    sales = db.query(Menu.itemName, func.sum(Order.price).label('sales_total'), func.sum(Order.quantity).label('quantity_total'))\
        .join(Order, Menu.id == Order.menuId)\
        .filter(Order.status != 'canceled')\
        .group_by(Menu.id)\
        .all()

    item_labels = [row[0] for row in sales]
    item_sales = [float(row[1] or 0) for row in sales]
    total_sales = sum(item_sales)
    item_percentages = [round((val / total_sales * 100), 2) if total_sales > 0 else 0 for val in item_sales]

    return templates.TemplateResponse('add_menu.html', {
        'request': request,
        'items': items,
        'user_role': user.get('user_role'),
        'current_month_total': current_total,
        'previous_month_total': prev_total,
        'sales_labels': item_labels,
        'sales_values': item_sales,
        'sales_percentages': item_percentages,
    })


@router.get('/load_menu')
async def load_menu(db: db_dependency, request: Request, user: dict = Depends(get_current_user)):
    items = list(db.query(Menu).all())
    return templates.TemplateResponse('menu_page.html', {'request': request, 'items': items, 'user_role': user.get('user_role')})


@router.post('/add_menu')
async def add_menue(db: db_dependency, itemName: str = Form(...), itemPrice: str = Form(...), itemDescription: str = Form(...), image: UploadFile = File(None)):
    try:
        # Validate the data using the Pydantic model
        menu_data = menuRequest(itemName=itemName, itemPrice=int(itemPrice), itemDescription=itemDescription)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors())
    
    image_base64 = None
    image_mime = None
    if image:
        image_data = await image.read()
        image_base64 = base64.b64encode(image_data).decode('utf-8')
        image_mime = image.content_type
    
    db_item = Menu(itemName=menu_data.itemName, itemPrice=menu_data.itemPrice, itemDescription=menu_data.itemDescription, imageBase64=image_base64, imageMimeType=image_mime)
    db.add(db_item)
    db.commit()
    return f'item added {menu_data.itemName}'


@router.post('/update_menu/{item_id}')
async def update_menu(item_id: int, db: db_dependency, itemName: str = Form(...), itemPrice: str = Form(...), itemDescription: str = Form(...), image: UploadFile = File(None)):
    try:
        # Validate the data using the Pydantic model
        menu_data = menuRequest(itemName=itemName, itemPrice=int(itemPrice), itemDescription=itemDescription)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors())
    
    existing = db.query(Menu).filter(Menu.id == item_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail='Item not found')
    existing.itemName = menu_data.itemName
    existing.itemPrice = menu_data.itemPrice
    existing.itemDescription = menu_data.itemDescription
    if image:
        image_data = await image.read()
        existing.imageBase64 = base64.b64encode(image_data).decode('utf-8')
        existing.imageMimeType = image.content_type
    db.commit()
    return f'item updated {existing.itemName}'


@router.post('/delete_menu/{item_id}')
async def delete_menu(item_id: int, db: db_dependency):
    existing = db.query(Menu).filter(Menu.id == item_id).first()
    if not existing:
        raise HTTPException(status_code=404, detail='Item not found')
    db.delete(existing)
    db.commit()
    return f'item deleted {item_id}'



