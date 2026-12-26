"""Isolated local multi-user simulation. Not a real identity provider."""
import secrets
import threading
import time
from fastapi import APIRouter, Cookie, HTTPException, Response
from pydantic import BaseModel
from . import db
from .access_policy import Principal, Assignment, filter_rows
from .llm import ask_inventory, AssistantError
from .feishu import make_message

router=APIRouter(prefix='/api/multi-demo')
USERS={'admin':{'name':'模拟管理员','role':'admin'},'alice':{'name':'模拟运营小林','role':'user'},'bob':{'name':'模拟运营小陈','role':'user'}}
DEFAULT={'alice':[{'shop':'模拟店铺','site':'美国','sku':'DEMO-101'},{'shop':'模拟店铺','site':'加拿大','sku':'DEMO-101'}], 'bob':[{'shop':'模拟店铺','site':'美国','sku':'DEMO-102'},{'shop':'模拟店铺','site':'英国','sku':'DEMO-103'}]}
SESSIONS={}
LOCK=threading.Lock()

class Login(BaseModel): user:str
class Allocation(BaseModel): user:str; keys:list[dict[str,str]]
class Question(BaseModel): question:str

def principal(token):
    with LOCK:
        session=SESSIONS.get(token or '')
        if not session or session[1]<time.time():
            SESSIONS.pop(token or '',None)
            raise HTTPException(401,'请先选择模拟员工')
        return session[0]

def scoped(user,rows):
    if USERS[user]['role']=='admin': return rows
    mapping=db.read('demo_multi_assignments',DEFAULT)
    entries=[Assignment('demo', user, x.get('shop',''), x.get('site',''), x.get('sku','')) for x in mapping.get(user,[])]
    return filter_rows(Principal('demo',user),entries,rows,mapping_verified=True,sync_fresh=True)

def rows_for(user):
    from .main import all_rows
    return scoped(user,all_rows())

@router.post('/login')
def login(body:Login,response:Response):
    if body.user not in USERS: raise HTTPException(400,'模拟员工不存在')
    token=secrets.token_urlsafe(32)
    with LOCK:
        for old in [k for k,v in SESSIONS.items() if v[1] < time.time()]: SESSIONS.pop(old,None)
        SESSIONS[token]=(body.user,time.time()+3600)
    response.set_cookie('demo_session',token,httponly=True,samesite='strict',max_age=3600,path='/api/multi-demo')
    return {'name':USERS[body.user]['name'],'role':USERS[body.user]['role'],'mode':'模拟登录，不是飞书真实认证'}

@router.post('/logout')
def logout(response:Response,demo_session:str|None=Cookie(None)):
    with LOCK: SESSIONS.pop(demo_session or '',None)
    response.delete_cookie('demo_session',path='/api/multi-demo')
    return {'ok':True}

@router.get('/me')
def me(demo_session:str|None=Cookie(None)):
    user=principal(demo_session)
    return {'id':user,**USERS[user]}

@router.get('/items')
def items(demo_session:str|None=Cookie(None)):
    return {'items':rows_for(principal(demo_session))}

@router.get('/reminder')
def reminder(demo_session:str|None=Cookie(None)):
    user=principal(demo_session)
    return {'text':make_message(rows_for(user),'模拟预览'), 'sent':False}

@router.post('/agent')
def agent(body:Question,demo_session:str|None=Cookie(None)):
    user=principal(demo_session)
    if not body.question.strip() or len(body.question)>500: raise HTTPException(400,'问题长度无效')
    try:return {'answer':ask_inventory(body.question,rows_for(user))}
    except AssistantError as exc: raise HTTPException(502,str(exc)) from None

@router.get('/assignments')
def assignments(demo_session:str|None=Cookie(None)):
    user=principal(demo_session)
    if USERS[user]['role']!='admin': raise HTTPException(403,'仅模拟管理员可查看分配')
    return {'users':[{'id':k,**v} for k,v in USERS.items() if v['role']=='user'], 'assignments':db.read('demo_multi_assignments',DEFAULT), 'items':rows_for(user)}

@router.put('/assignments')
def set_assignments(body:Allocation,demo_session:str|None=Cookie(None)):
    user=principal(demo_session)
    if USERS[user]['role']!='admin': raise HTTPException(403,'仅模拟管理员可修改分配')
    if body.user not in USERS or USERS[body.user]['role']!='user': raise HTTPException(400,'模拟员工无效')
    allowed={(r['shop'],r['site'],r['sku']) for r in rows_for(user)}
    requested=[(x.get('shop'),x.get('site'),x.get('sku')) for x in body.keys]
    if len(requested)!=len(set(requested)) or any(x not in allowed for x in requested): raise HTTPException(400,'商品无效或重复')
    mapping=db.read('demo_multi_assignments',DEFAULT)
    mapping[body.user]=[{'shop':x[0],'site':x[1],'sku':x[2]} for x in requested]
    db.write('demo_multi_assignments',mapping)
    return {'ok':True}
