"""Demo workspace boundaries and scoped storage."""
import hashlib
import secrets
import time
import uuid
from fastapi import HTTPException
from sqlalchemy import update
from . import db
from .demo import seed, DEFAULTS

def key(workspace, name):
    return f'workspace:{workspace}:{name}'

def read(workspace, name, default=None):
    return db.read(key(workspace, name), default)

def write(workspace, name, value):
    db.write(key(workspace, name), value)

def memberships(uid):
    with db.Session() as session:
        rows = session.query(db.Workspace, db.WorkspaceMember).join(db.WorkspaceMember, db.Workspace.id == db.WorkspaceMember.workspace_id).filter(db.WorkspaceMember.open_id == uid).all()
        return [{'id':w.id,'name':w.name,'role':m.role} for w,m in rows]

def create(uid, name):
    workspace = str(uuid.uuid4())
    # Create the workspace, owner and independent simulated data atomically.
    with db.Session.begin() as session:
        session.add(db.Workspace(id=workspace,name=name,owner_id=uid))
        session.add(db.WorkspaceMember(workspace_id=workspace,open_id=uid,role='admin'))
        session.add_all([db.Record(key=key(workspace,'items'),data={'items':seed()}),
                         db.Record(key=key(workspace,'params'),data=DEFAULTS)])
    return workspace

def invite(workspace):
    token = secrets.token_urlsafe(32)
    digest = hashlib.sha256(token.encode()).hexdigest()
    with db.Session.begin() as session:
        session.add(db.WorkspaceInvite(digest=digest,workspace_id=workspace,expires=int(time.time())+86400,used=False))
    return token

def join(uid, token):
    digest=hashlib.sha256(token.encode()).hexdigest()
    with db.Session.begin() as session:
        invitation=session.get(db.WorkspaceInvite,digest)
        if not invitation or invitation.used or invitation.expires <= int(time.time()):
            raise HTTPException(400,'邀请无效、已使用或已过期')
        workspace=invitation.workspace_id
        if session.get(db.WorkspaceMember,(workspace,uid)):
            raise HTTPException(400,'你已经是该空间的成员')
        claimed=session.execute(update(db.WorkspaceInvite).where(db.WorkspaceInvite.digest==digest, db.WorkspaceInvite.used==False, db.WorkspaceInvite.expires>int(time.time())).values(used=True))
        if claimed.rowcount != 1: raise HTTPException(400,'邀请已使用或已过期')
        session.add(db.WorkspaceMember(workspace_id=workspace,open_id=uid,role='user'))
    return workspace
