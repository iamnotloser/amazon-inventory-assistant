import os
from sqlalchemy import create_engine, String, JSON, Boolean, Integer
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker
from sqlalchemy.exc import OperationalError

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

class PersonalReminderSetting(Base):
    __tablename__ = 'personal_reminder_settings'
    tenant: Mapped[str] = mapped_column(String(200), primary_key=True)
    open_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False)
    time: Mapped[str] = mapped_column(String(5), default='09:00')

class PersonalReminderRun(Base):
    __tablename__ = 'personal_reminder_runs'
    tenant: Mapped[str] = mapped_column(String(200), primary_key=True)
    open_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    day: Mapped[str] = mapped_column(String(10), primary_key=True)
    state: Mapped[str] = mapped_column(String(32))
    detail: Mapped[str] = mapped_column(String(255), default='')

class Workspace(Base):
    __tablename__ = 'workspaces'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    owner_id: Mapped[str] = mapped_column(String(200))

class WorkspaceMember(Base):
    __tablename__ = 'workspace_members'
    workspace_id: Mapped[str] = mapped_column(String(36), primary_key=True)
    open_id: Mapped[str] = mapped_column(String(200), primary_key=True)
    role: Mapped[str] = mapped_column(String(16))

class WorkspaceInvite(Base):
    __tablename__ = 'workspace_invites'
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    workspace_id: Mapped[str] = mapped_column(String(36))
    expires: Mapped[int] = mapped_column(Integer)
    used: Mapped[bool] = mapped_column(Boolean, default=False)

engine = create_engine(os.getenv('DATABASE_URL', 'sqlite:///./stock_planner.db'), connect_args={'check_same_thread': False} if not os.getenv('DATABASE_URL') or os.getenv('DATABASE_URL', '').startswith('sqlite') else {})
Session = sessionmaker(bind=engine)
def initialize():
    # Separate local processes can start simultaneously and race to create tables.
    for attempt in range(3):
        try:
            Base.metadata.create_all(engine)
            return
        except OperationalError as exc:
            if 'already exists' not in str(exc).lower() or attempt == 2:
                raise
def read(key, default=None):
    with Session() as db:
        row = db.get(Record, key)
        return row.data if row else default
def write(key, data):
    with Session.begin() as db:
        row = db.get(Record, key)
        if row: row.data = data
        else: db.add(Record(key=key, data=data))
