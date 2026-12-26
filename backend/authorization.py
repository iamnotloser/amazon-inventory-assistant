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
    config=settings()
    tenant=config.get('FEISHU_TENANT_KEY') or (db.read('feishu_trusted_tenant') or {}).get('tenant')
    if not tenant or not secrets.compare_digest(tenant,session['tenant']): raise HTTPException(403,'企业身份无效')
    return {**session,'admin':secrets.compare_digest(session['open_id'],config['FEISHU_ADMIN_OPEN_ID'])}

def authorized_rows(user, rows):
    if user['admin']: return rows
    record=db.read('feishu_assignments',{})
    key=user['tenant']+'|'+user['open_id']
    entries=[Assignment(user['tenant'],user['open_id'],x.get('shop',''),x.get('site',''),x.get('sku','')) for x in record.get(key,[])]
    return filter_rows(Principal(user['tenant'],user['open_id']),entries,rows,mapping_verified=True,sync_fresh=True)
