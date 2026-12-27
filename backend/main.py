import os
import time
from typing import Literal
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from . import db
from .demo import DEFAULTS, seed, add_missing_examples, with_mock_logistics
from .engine import forecast
from .rules import resolve_params
from .shipping import DEFAULT_CHANNELS, compare_channels, separate_countries
from .llm import AssistantError, ask_inventory
from .feishu import config as feishu_config
from .personal_reminders import setting_for, scheduler_active
from .multi_demo import router as multi_demo_router
from .feishu_login import router as feishu_login_router, settings as login_settings, sessions, lock
from .authorization import require_session, authorized_rows
from . import workspaces as ws

@asynccontextmanager
async def lifespan(app):
    db.initialize()
    existing = db.read('items')
    if existing is None: db.write('items', {'items': seed()})
    else:
        updated, added = add_missing_examples(existing)
        if added: db.write('items', updated)
    if db.read('params') is None: db.write('params', DEFAULTS)
    yield

app = FastAPI(title='库存与补货决策系统（模拟）', lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
app.include_router(multi_demo_router)
app.include_router(feishu_login_router)
APP_ORIGIN = os.getenv('APP_ORIGIN', 'http://127.0.0.1:3100').rstrip('/')
app.add_middleware(CORSMiddleware, allow_origins=[APP_ORIGIN], allow_methods=['*'], allow_headers=['*'])

@app.middleware('http')
async def guard_api(request: Request, call_next):
    path=request.url.path
    if path.startswith('/api/multi-demo'):
        return JSONResponse({'detail':'模拟身份入口已关闭'},status_code=404)
    if path.startswith('/api/') and path not in ('/api/auth/login','/api/auth/callback','/api/auth/me'):
        if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') != APP_ORIGIN:
            return JSONResponse({'detail':'请求来源无效'},status_code=403)
        if path.startswith('/api/workspaces'):
            with lock: identity=sessions.get(request.cookies.get('feishu_session',''))
            if not identity or identity['expires']<=time.time(): return JSONResponse({'detail':'请先登录飞书'},status_code=401)
            request.state.identity=identity
            return await call_next(request)
        try: user=require_session(request)
        except HTTPException as exc: return JSONResponse({'detail':exc.detail},status_code=exc.status_code)
        request.state.user=user
        public_read=(request.method=='GET' and (path=='/api/items' or path.startswith('/api/items/') or path in ('/api/params','/api/channels','/api/reminder')))
        user_action=request.method=='POST' and path in ('/api/agent','/api/auth/logout')
        if not (public_read or user_action or (user['admin'] and (path.startswith('/api/access/') or path in ('/api/params','/api/channels','/api/rules') or path.startswith('/api/rules/') or path.startswith('/api/site-rules/')))):
            return JSONResponse({'detail':'无权执行此操作'},status_code=403)
    return await call_next(request)

class Params(BaseModel):
    purchase: int = Field(ge=0,le=365)
    transport: int = Field(ge=0,le=365)
    receiving: int = Field(ge=0,le=365)
    safety: int = Field(ge=0,le=365)
    target_days: int = Field(ge=1,le=365)
    horizon: int = Field(ge=1,le=730)

class Question(BaseModel): question: str = Field(min_length=1,max_length=500)

class AccessKey(BaseModel):
    shop:str; site:str; sku:str
class UserAccess(BaseModel):
    open_id:str = Field(min_length=1,max_length=200)
    items:list[AccessKey] = Field(max_length=5000)

class UserReminder(BaseModel):
    open_id:str = Field(min_length=1,max_length=200)
    enabled:bool
    time:str = Field(pattern=r'^([01]\d|2[0-3]):[0-5]\d$')

class UserRole(BaseModel):
    open_id:str = Field(min_length=1,max_length=200)
    role:Literal['admin','user']

class WorkspaceName(BaseModel):
    name:str = Field(min_length=1,max_length=80)
class WorkspaceToken(BaseModel):
    token:str = Field(min_length=16,max_length=128)
class WorkspaceChoice(BaseModel):
    workspace_id:str = Field(min_length=1,max_length=36)

@app.get('/api/workspaces')
def list_workspaces(request:Request):
    return {'workspaces':ws.memberships(request.state.identity['open_id'])}

@app.post('/api/workspaces')
def create_workspace(body:WorkspaceName,request:Request):
    name=body.name.strip()
    if not name: raise HTTPException(400,'请输入空间名称')
    workspace=ws.create(request.state.identity['open_id'],name)
    with lock: request.state.identity['workspace_id']=workspace
    return {'workspace_id':workspace}

@app.post('/api/workspaces/switch')
def switch_workspace(body:WorkspaceChoice,request:Request):
    if not any(x['id']==body.workspace_id for x in ws.memberships(request.state.identity['open_id'])):
        raise HTTPException(403,'无权访问该空间')
    with lock: request.state.identity['workspace_id']=body.workspace_id
    return {'ok':True}

@app.post('/api/workspaces/invite')
def create_invite(request:Request):
    user=require_session(request)
    if not user['admin']: raise HTTPException(403,'仅管理员可邀请成员')
    return {'token':ws.invite(user['workspace_id']),'expires_in':86400}

@app.post('/api/workspaces/join')
def join_workspace(body:WorkspaceToken,request:Request):
    workspace=ws.join(request.state.identity['open_id'],body.token)
    with lock: request.state.identity['workspace_id']=workspace
    return {'workspace_id':workspace}

class Channel(BaseModel):
    id: str = Field(min_length=1, max_length=80)
    name: str = Field(min_length=1, max_length=100)
    sites: list[str] = Field(min_length=1)
    min_days: int = Field(ge=0, le=365, strict=True)
    max_days: int = Field(ge=0, le=365, strict=True)
    @model_validator(mode='after')
    def check_range(self):
        if self.min_days > self.max_days: raise ValueError('最短时效不能超过最长时效')
        return self

class Channels(BaseModel):
    channels: list[Channel] = Field(max_length=100)
    @model_validator(mode='after')
    def unique_ids(self):
        if len({c.id for c in self.channels}) != len(self.channels): raise ValueError('渠道标识重复')
        return self

class RuleOverrides(BaseModel):
    model_config = {'extra': 'forbid'}
    purchase: int | None = Field(default=None, ge=0, le=365, strict=True)
    transport: int | None = Field(default=None, ge=0, le=365, strict=True)
    receiving: int | None = Field(default=None, ge=0, le=365, strict=True)
    safety: int | None = Field(default=None, ge=0, le=365, strict=True)
    target_days: int | None = Field(default=None, ge=1, le=365, strict=True)
    horizon: int | None = Field(default=None, ge=1, le=730, strict=True)

def all_rows(workspace):
    params = ws.read(workspace, 'params', DEFAULTS)
    rules = ws.read(workspace, 'rules', {'sites': {}, 'skus': {}})
    channels = separate_countries(ws.read(workspace, 'channels', {'channels': DEFAULT_CHANNELS})['channels'])
    rows = []
    for item in ws.read(workspace, 'items', {'items':[]})['items']:
        item = with_mock_logistics(item)
        effective, sources = resolve_params(params, rules, item)
        result = forecast(item, effective)
        rows.append({**item, 'effective_params': effective, 'param_sources': sources, 'result': result,
                     'shipping_options': compare_channels(item, result, effective, channels)})
    return rows

@app.get('/api/items')
def items(request:Request): return {'mode':'模拟数据', 'items':authorized_rows(request.state.user,all_rows(request.state.user['workspace_id']))}

@app.get('/api/access/users')
def access_users(request:Request):
    workspace=request.state.user['workspace_id']
    with db.Session() as session:
        members=session.query(db.WorkspaceMember).filter_by(workspace_id=workspace).all()
        roles={m.open_id:m.role for m in members}
    users=db.read('feishu_users',{})
    assignments=ws.read(workspace,'assignments',{})
    return {'users':[{'open_id':uid,'name':users.get(uid,{}).get('name','飞书用户'),'role':role,'items':assignments.get(uid,[]),'reminder':{'enabled':False,'time':'09:00','timezone':'Asia/Shanghai','last_run':None}} for uid,role in roles.items() if uid!=request.state.user['open_id']], 'items':all_rows(workspace), 'source':'模拟数据', 'scheduler_active':False}

@app.put('/api/access/role')
def set_role(body:UserRole,request:Request):
    workspace=request.state.user['workspace_id']
    if body.open_id==request.state.user['open_id']: raise HTTPException(400,'不能修改自己的角色')
    with db.Session.begin() as session:
        member=session.get(db.WorkspaceMember,(workspace,body.open_id))
        if not member: raise HTTPException(404,'该成员不属于当前空间')
        owner=session.get(db.Workspace,workspace)
        if owner.owner_id==body.open_id: raise HTTPException(400,'不能修改空间创建者的角色')
        member.role=body.role
    return {'ok':True,'role':body.role}

@app.put('/api/access/reminder')
def set_user_reminder(body:UserReminder,request:Request):
    raise HTTPException(409,'企业空间的定时提醒尚未接入')

@app.put('/api/access/assignments')
def set_access(body:UserAccess,request:Request):
    workspace=request.state.user['workspace_id']
    if body.open_id==request.state.user['open_id']: raise HTTPException(400,'不能修改自己的分配')
    with db.Session() as session:
        if not session.get(db.WorkspaceMember,(workspace,body.open_id)): raise HTTPException(404,'该成员不属于当前空间')
    valid={(r['shop'],r['site'],r['sku']) for r in all_rows(workspace)}
    selected=[(x.shop,x.site,x.sku) for x in body.items]
    if len(set(selected))!=len(selected) or any(x not in valid for x in selected): raise HTTPException(400,'商品不存在或重复')
    assignments=ws.read(workspace,'assignments',{})
    assignments[body.open_id]=[x.model_dump() for x in body.items]
    ws.write(workspace,'assignments',assignments)
    return {'ok':True}
@app.get('/api/params')
def params(request:Request): return ws.read(request.state.user['workspace_id'], 'params', DEFAULTS)
@app.get('/api/channels')
def get_channels(request:Request): return {'channels': separate_countries(ws.read(request.state.user['workspace_id'], 'channels', {'channels': DEFAULT_CHANNELS})['channels'])}
@app.put('/api/channels')
def update_channels(value: Channels, request:Request):
    data = value.model_dump(); ws.write(request.state.user['workspace_id'], 'channels', data); return data
@app.put('/api/params')
def update_params(value: Params, request:Request):
    data = value.model_dump(); ws.write(request.state.user['workspace_id'], 'params', data); return data
@app.get('/api/rules')
def get_rules(request:Request): return ws.read(request.state.user['workspace_id'], 'rules', {'sites': {}, 'skus': {}})
@app.put('/api/site-rules/{site}/{sku}')
def update_site_sku_rule(site: str, sku: str, value: RuleOverrides, request:Request):
    workspace=request.state.user['workspace_id']
    items = ws.read(workspace, 'items', {'items': []})['items']
    if not any(item['site'] == site and item['sku'] == sku for item in items):
        raise HTTPException(404, '该站点下找不到指定 SKU')
    rules = ws.read(workspace, 'rules', {'sites': {}, 'skus': {}})
    grouped = rules.setdefault('site_skus', {})
    changes = value.model_dump(exclude_none=True)
    if changes:
        grouped.setdefault(site, {})[sku] = changes
    elif site in grouped:
        grouped[site].pop(sku, None)
        if not grouped[site]: del grouped[site]
    ws.write(workspace, 'rules', rules)
    return rules
@app.put('/api/rules/{kind}/{identifier}')
def update_rule(kind: str, identifier: str, value: RuleOverrides, request:Request):
    workspace=request.state.user['workspace_id']
    if kind not in ('sites', 'skus'):
        raise HTTPException(400, '规则类型无效')
    items = ws.read(workspace, 'items', {'items': []})['items']
    field = 'site' if kind == 'sites' else 'sku'
    if identifier not in {item[field] for item in items}:
        raise HTTPException(404, '找不到指定站点或 SKU')
    rules = ws.read(workspace, 'rules', {'sites': {}, 'skus': {}})
    changes = value.model_dump(exclude_none=True)
    if changes: rules[kind][identifier] = changes
    else: rules[kind].pop(identifier, None)
    ws.write(workspace, 'rules', rules)
    return rules
@app.get('/api/items/{sku}/{site}')
def item(sku:str, site:str, request:Request):
    row = next((x for x in authorized_rows(request.state.user,all_rows(request.state.user['workspace_id'])) if x['sku']==sku and x['site']==site),None)
    if not row: raise HTTPException(404,'未找到商品')
    return row
@app.get('/api/reminder')
def reminder(request:Request):
    selected = [x for x in authorized_rows(request.state.user,all_rows(request.state.user['workspace_id'])) if x['result']['status'] in ('需立即关注','需要备货')]
    configuration={'enabled':False,'configured':False,'scheduler_active':False,'time':'09:00','timezone':'Asia/Shanghai','last_run':None}
    return {'mode':'空间模拟预览', 'schedule':'暂未启用', 'items':[{'sku':x['sku'],'site':x['site'],'status':x['result']['status'],'purchase':x['result'].get('purchase_qty'),'ship':x['result'].get('ship_qty')} for x in selected], 'configuration':configuration}

@app.post('/api/agent')
def agent(body: Question, request:Request):
    try:
        return {'mode':'大模型查询 · 模拟数据', 'answer':ask_inventory(body.question, authorized_rows(request.state.user,all_rows(request.state.user['workspace_id'])))}
    except AssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
