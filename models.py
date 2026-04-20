from  database import base
from sqlalchemy import Column, Integer, String, ForeignKey, DateTime
from datetime import datetime


class User(base):
    __tablename__ = 'users'
    id = Column(Integer, primary_key = True, index = True)
    userName = Column(String)
    phoneNumber = Column(String)
    totalCost = Column(Integer)
    role = Column(String, default='customer')


class Menu(base):
    __tablename__ = 'menus'
    id = Column(Integer, primary_key = True, index = True)
    itemName = Column(String)
    itemPrice = Column(Integer)
    itemDescription = Column(String)
    imageBase64 = Column(String)
    imageMimeType = Column(String)

class Cart(base):
    __tablename__ = 'cart'
    id = Column(Integer, primary_key = True, index = True)
    userId = Column(Integer, ForeignKey('users.id'))
    menuId = Column(Integer, ForeignKey('menus.id'))
    quantity = Column(Integer)

class Order(base):
    __tablename__ = 'orders'
    id = Column(Integer, primary_key = True, index = True)
    userId = Column(Integer, ForeignKey('users.id'))
    cartId = Column(Integer, ForeignKey('cart.id'))
    menuId = Column(Integer, ForeignKey('menus.id'))
    quantity = Column(Integer)
    status = Column(String , default = 'pending')
    price = Column(Integer)
    created_at = Column(DateTime, default=datetime.utcnow)

