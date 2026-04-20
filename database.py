from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.declarative import declarative_base

database = 'sqlite:///./cm_database.db'

engine = create_engine(database, connect_args={'check_same_thread' : False})
sessionLocal = sessionmaker(bind = engine,autoflush = False, autocommit = False)
base = declarative_base()