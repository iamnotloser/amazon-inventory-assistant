"""Server-side authentication and scoped access for local demo data."""
import secrets
import time
from fastapi import HTTPException, Request
from . import db
from .access_policy import Assignment, Principal, filter_rows
from .feishu_login import lock, sessions, settings

def require_session(request:Request):
    with lock: session=sessions.get(request.cookies.get('feishu_session',''))
    if not session or session['expires']<=time.time(): raise HTTPException(401,'请先登录飞书')
    workspace=session.get('workspace_id')
    with db.Session() as dbsession:
        member=dbsession.get(db.WorkspaceMember,(workspace,session['open_id'])) if workspace else None
        if not member: raise HTTPException(403,'请选择你所属的企业空间')
        return {**session,'admin':member.role=='admin'}

def authorized_rows(user, rows):
    if user['admin']: return rows
    from .workspaces import read
    record=read(user['workspace_id'],'assignments',{})
    key=user['open_id']
    entries=[Assignment(user['tenant'],user['open_id'],x.get('shop',''),x.get('site',''),x.get('sku','')) for x in record.get(key,[])]
    return filter_rows(Principal(user['tenant'],user['open_id']),entries,rows,mapping_verified=True,sync_fresh=True)
