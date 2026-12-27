"""Feishu login for the local-only workbench."""
import os
import secrets
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit
from authlib.integrations.httpx_client import OAuth2Client
from authlib.integrations.base_client.errors import OAuthError
import httpx
from dotenv import dotenv_values
from fastapi import APIRouter, Cookie, HTTPException, Response
from fastapi.responses import RedirectResponse
from . import db

router=APIRouter(prefix='/api/auth')
AUTH_URL='https://accounts.feishu.cn/open-apis/authen/v1/authorize'
TOKEN_URL='https://accounts.feishu.cn/oauth/v3/token'
USER_URL='https://open.feishu.cn/open-apis/authen/v1/user_info'
flows={}
sessions={}
lock=threading.Lock()

def settings():
    c={**dotenv_values(Path(__file__).resolve().parent.parent/'.env'),**os.environ}
    names=('FEISHU_APP_ID','FEISHU_APP_SECRET','FEISHU_ADMIN_OPEN_ID','FEISHU_REDIRECT_URI')
    if any(not c.get(x) for x in names): raise HTTPException(503,'飞书登录配置不完整')
    origin=(c.get('APP_ORIGIN') or 'http://127.0.0.1:3100').rstrip('/')
    expected=origin+'/api/auth/callback'
    u=urlsplit(c['FEISHU_REDIRECT_URI'])
    if c['FEISHU_REDIRECT_URI']!=expected or u.query or u.fragment or u.username or (u.scheme not in ('http','https')):
        raise HTTPException(503,'回调地址必须与 APP_ORIGIN 一致')
    c['_secure']=origin.startswith('https://')
    return c

@router.get('/login')
def login():
    c=settings()
    state=secrets.token_urlsafe(32); verifier=secrets.token_urlsafe(64); nonce=secrets.token_urlsafe(32)
    with OAuth2Client(c['FEISHU_APP_ID'],c['FEISHU_APP_SECRET'],redirect_uri=c['FEISHU_REDIRECT_URI'],code_challenge_method='S256',timeout=15,follow_redirects=False) as client:
        url,_=client.create_authorization_url(AUTH_URL,state=state,code_verifier=verifier)
    with lock:
        now=time.time()
        for key in [k for k,v in flows.items() if v['expires']<=now]: flows.pop(key,None)
        flows[nonce]={'state':state,'verifier':verifier,'expires':now+300}
    response=RedirectResponse(url,status_code=302,headers={'Cache-Control':'no-store'})
    response.set_cookie('feishu_flow',nonce,httponly=True,samesite='lax',max_age=300,path='/api/auth/callback',secure=bool(c.get('_secure')))
    return response

@router.get('/callback')
def callback(code:str='',state:str='',feishu_flow:str|None=Cookie(None)):
    c=settings()
    with lock: flow=flows.pop(feishu_flow or '',None)
    if not flow or flow['expires']<=time.time() or not state or not secrets.compare_digest(state,flow['state']) or not code:
        raise HTTPException(400,'登录验证失败，请重新开始')
    try:
        with OAuth2Client(c['FEISHU_APP_ID'],c['FEISHU_APP_SECRET'],redirect_uri=c['FEISHU_REDIRECT_URI'],token_endpoint_auth_method='client_secret_post',timeout=15,follow_redirects=False) as client:
            token=client.fetch_token(TOKEN_URL,grant_type='authorization_code',code=code,code_verifier=flow['verifier'])
            access=token.get('access_token')
            if not access: raise ValueError()
            response=client.get(USER_URL,headers={'Authorization':'Bearer '+access})
            response.raise_for_status(); payload=response.json()
        profile=payload.get('data',{})
        if payload.get('code') != 0 or not profile.get('open_id') or not profile.get('tenant_key'): raise ValueError()
    except (httpx.HTTPError,OAuthError,ValueError,KeyError,TypeError):
        raise HTTPException(502,'飞书身份验证失败，请检查应用配置或稍后重试') from None
    # 任何飞书账号均可登录；新成员默认普通员工，首次登录自动分配默认商品，可在员工权限页调整。
    is_config_admin=secrets.compare_digest(profile['open_id'],c['FEISHU_ADMIN_OPEN_ID'])
    if is_config_admin and not db.read('feishu_trusted_tenant'):
        db.write('feishu_trusted_tenant',{'tenant':profile['tenant_key']})
    users=db.read('feishu_users',{})
    previous=users.get(profile['open_id'],{})
    is_new=profile['open_id'] not in users
    users[profile['open_id']]={'name':str(profile.get('name') or '飞书用户')[:100], 'tenant':profile['tenant_key'],
                               'role':'admin' if is_config_admin else previous.get('role','user')}
    db.write('feishu_users',users)
    session=secrets.token_urlsafe(32)
    with lock:
        now=time.time()
        for key in [k for k,v in sessions.items() if v['expires']<=now]: sessions.pop(key,None)
        sessions[session]={'open_id':profile['open_id'],'tenant':profile['tenant_key'],'expires':now+3600}
    result=RedirectResponse('/?feishu_login=ok',status_code=303,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    result.delete_cookie('feishu_flow',path='/api/auth/callback')
    result.set_cookie('feishu_session',session,httponly=True,samesite='strict',max_age=3600,path='/api',secure=bool(c.get('_secure')))
    return result

@router.get('/me')
def me(feishu_session:str|None=Cookie(None)):
    with lock: value=sessions.get(feishu_session or '')
    if not value or value['expires']<=time.time(): raise HTTPException(401,'请先登录飞书')
    from .workspaces import memberships
    spaces=memberships(value['open_id'])
    active=next((x for x in spaces if x['id']==value.get('workspace_id')),None)
    return {'authenticated':True,'role':active['role'] if active else None,'workspace':active,'workspaces':spaces,'mode':'飞书登录'}

@router.post('/logout')
def logout(response:Response,feishu_session:str|None=Cookie(None)):
    with lock: sessions.pop(feishu_session or '',None)
    response.delete_cookie('feishu_session',path='/api')
    return {'ok':True}
