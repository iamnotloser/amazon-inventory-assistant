from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field, model_validator
from . import db
from .demo import DEFAULTS, seed, add_missing_examples
from .engine import forecast
from .rules import resolve_params
from .shipping import DEFAULT_CHANNELS, compare_channels, separate_countries
from .llm import AssistantError, ask_inventory
from .feishu import status as reminder_status
from .multi_demo import router as multi_demo_router
from .feishu_login import router as feishu_login_router
from .authorization import require_session, authorized_rows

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
app.add_middleware(CORSMiddleware, allow_origins=['http://127.0.0.1:3100'], allow_methods=['*'], allow_headers=['*'])

@app.middleware('http')
async def guard_api(request: Request, call_next):
    path=request.url.path
    if path.startswith('/api/multi-demo'):
        return JSONResponse({'detail':'模拟身份入口已关闭'},status_code=404)
    if path.startswith('/api/') and path not in ('/api/auth/login','/api/auth/callback','/api/auth/me'):
        if request.method not in ('GET','HEAD','OPTIONS') and request.headers.get('origin') != 'http://127.0.0.1:3100':
            return JSONResponse({'detail':'请求来源无效'},status_code=403)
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

def all_rows():
    params = db.read('params', DEFAULTS)
    rules = db.read('rules', {'sites': {}, 'skus': {}})
    channels = separate_countries(db.read('channels', {'channels': DEFAULT_CHANNELS})['channels'])
    rows = []
    for item in db.read('items', {'items':[]})['items']:
        effective, sources = resolve_params(params, rules, item)
        result = forecast(item, effective)
        rows.append({**item, 'effective_params': effective, 'param_sources': sources, 'result': result,
                     'shipping_options': compare_channels(item, result, effective, channels)})
    return rows

@app.get('/api/items')
def items(request:Request): return {'mode':'模拟数据', 'items':authorized_rows(request.state.user,all_rows())}

@app.get('/api/access/users')
def access_users(request:Request):
    tenant=request.state.user['tenant']
    users=db.read('feishu_users',{})
    assignments=db.read('feishu_assignments',{})
    return {'users':[{'open_id':uid,'name':u['name'],'items':assignments.get(tenant+'|'+uid,[])} for uid,u in users.items() if u.get('tenant')==tenant and uid!=request.state.user['open_id']], 'items':all_rows(), 'source':'手动分配的模拟数据'}

@app.put('/api/access/assignments')
def set_access(body:UserAccess,request:Request):
    tenant=request.state.user['tenant']
    users=db.read('feishu_users',{})
    if body.open_id==request.state.user['open_id'] or users.get(body.open_id,{}).get('tenant')!=tenant: raise HTTPException(400,'只能分配给已登录过的同企业成员')
    valid={(r['shop'],r['site'],r['sku']) for r in all_rows()}
    selected=[(x.shop,x.site,x.sku) for x in body.items]
    if len(set(selected))!=len(selected) or any(x not in valid for x in selected):raise HTTPException(400,'商品不存在或重复')
    assignments=db.read('feishu_assignments',{})
    assignments[tenant+'|'+body.open_id]=[x.model_dump() for x in body.items]
    db.write('feishu_assignments',assignments)
    return {'ok':True}
@app.get('/api/params')
def params(): return db.read('params', DEFAULTS)
@app.get('/api/channels')
def get_channels(): return {'channels': separate_countries(db.read('channels', {'channels': DEFAULT_CHANNELS})['channels'])}
@app.put('/api/channels')
def update_channels(value: Channels):
    data = value.model_dump(); db.write('channels', data); return data
@app.put('/api/params')
def update_params(value: Params):
    data = value.model_dump(); db.write('params', data); return data
@app.get('/api/rules')
def get_rules(): return db.read('rules', {'sites': {}, 'skus': {}})
@app.put('/api/site-rules/{site}/{sku}')
def update_site_sku_rule(site: str, sku: str, value: RuleOverrides):
    items = db.read('items', {'items': []})['items']
    if not any(item['site'] == site and item['sku'] == sku for item in items):
        raise HTTPException(404, '该站点下找不到指定 SKU')
    rules = db.read('rules', {'sites': {}, 'skus': {}})
    grouped = rules.setdefault('site_skus', {})
    changes = value.model_dump(exclude_none=True)
    if changes:
        grouped.setdefault(site, {})[sku] = changes
    elif site in grouped:
        grouped[site].pop(sku, None)
        if not grouped[site]: del grouped[site]
    db.write('rules', rules)
    return rules
@app.put('/api/rules/{kind}/{identifier}')
def update_rule(kind: str, identifier: str, value: RuleOverrides):
    if kind not in ('sites', 'skus'):
        raise HTTPException(400, '规则类型无效')
    items = db.read('items', {'items': []})['items']
    field = 'site' if kind == 'sites' else 'sku'
    if identifier not in {item[field] for item in items}:
        raise HTTPException(404, '找不到指定站点或 SKU')
    rules = db.read('rules', {'sites': {}, 'skus': {}})
    changes = value.model_dump(exclude_none=True)
    if changes: rules[kind][identifier] = changes
    else: rules[kind].pop(identifier, None)
    db.write('rules', rules)
    return rules
@app.get('/api/items/{sku}/{site}')
def item(sku:str, site:str, request:Request):
    row = next((x for x in authorized_rows(request.state.user,all_rows()) if x['sku']==sku and x['site']==site),None)
    if not row: raise HTTPException(404,'未找到商品')
    return row
@app.get('/api/reminder')
def reminder(request:Request):
    selected = [x for x in authorized_rows(request.state.user,all_rows()) if x['result']['status'] in ('需立即关注','需要备货')]
    return {'mode':'模拟数据预览', 'schedule':'每天 09:00', 'items':[{'sku':x['sku'],'site':x['site'],'status':x['result']['status'],'purchase':x['result'].get('purchase_qty'),'ship':x['result'].get('ship_qty')} for x in selected], 'configuration':reminder_status()}
@app.post('/api/agent')
def agent(body: Question, request:Request):
    try:
        return {'mode':'大模型查询 · 模拟数据', 'answer':ask_inventory(body.question, authorized_rows(request.state.user,all_rows()))}
    except AssistantError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
