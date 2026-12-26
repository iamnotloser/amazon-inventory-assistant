import os
from sqlalchemy import create_engine, String, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

class Base(DeclarativeBase): pass
class Record(Base):
    __tablename__ = 'records'
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    data: Mapped[dict] = mapped_column(JSON)

class ReminderRun(Base):
    __tablename__ = 'reminder_runs'
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    state: Mapped[str] = mapped_column(String(32))
    detail: Mapped[str] = mapped_column(String(255), default='')

engine = create_engine(os.getenv('DATABASE_URL', 'sqlite:///./stock_planner.db'), connect_args={'check_same_thread': False} if not os.getenv('DATABASE_URL') or os.getenv('DATABASE_URL', '').startswith('sqlite') else {})
Session = sessionmaker(bind=engine)
def initialize(): Base.metadata.create_all(engine)
def read(key, default=None):
    with Session() as db:
        row = db.get(Record, key)
        return row.data if row else default
def write(key, data):
    with Session.begin() as db:
        row = db.get(Record, key)
        if row: row.data = data
        else: db.add(Record(key=key, data=data))
