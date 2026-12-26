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
    u=urlsplit(c['FEISHU_REDIRECT_URI'])
    if (u.scheme,u.hostname,u.port,u.path)!=('http','127.0.0.1',3100,'/api/auth/callback') or u.query or u.fragment or u.username:
        raise HTTPException(503,'当前仅支持指定本机回调地址')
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
    response.set_cookie('feishu_flow',nonce,httponly=True,samesite='lax',max_age=300,path='/api/auth/callback')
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
    # Until company tenant is pinned, only the configured administrator can establish it.
    known=db.read('feishu_trusted_tenant')
    expected=c.get('FEISHU_TENANT_KEY') or (known or {}).get('tenant')
    is_admin=secrets.compare_digest(profile['open_id'],c['FEISHU_ADMIN_OPEN_ID'])
    if expected and not secrets.compare_digest(profile['tenant_key'],expected): raise HTTPException(403,'当前飞书企业无权登录')
    if not expected:
        if not is_admin: raise HTTPException(403,'请由配置的管理员先完成登录')
        db.write('feishu_trusted_tenant',{'tenant':profile['tenant_key']})
    users=db.read('feishu_users',{})
    users[profile['open_id']]={'name':str(profile.get('name') or '飞书用户')[:100], 'tenant':profile['tenant_key']}
    db.write('feishu_users',users)
    session=secrets.token_urlsafe(32)
    with lock:
        now=time.time()
        for key in [k for k,v in sessions.items() if v['expires']<=now]: sessions.pop(key,None)
        sessions[session]={'open_id':profile['open_id'],'tenant':profile['tenant_key'],'admin':is_admin,'expires':now+3600}
    result=RedirectResponse('/?feishu_login=ok',status_code=303,headers={'Cache-Control':'no-store','Referrer-Policy':'no-referrer'})
    result.delete_cookie('feishu_flow',path='/api/auth/callback')
    result.set_cookie('feishu_session',session,httponly=True,samesite='strict',max_age=3600,path='/api')
    return result

@router.get('/me')
def me(feishu_session:str|None=Cookie(None)):
    with lock: value=sessions.get(feishu_session or '')
    if not value or value['expires']<=time.time(): raise HTTPException(401,'请先登录飞书')
    return {'authenticated':True,'role':'admin' if value['admin'] else 'user','mode':'本机飞书登录'}

@router.post('/logout')
def logout(response:Response,feishu_session:str|None=Cookie(None)):
    with lock: sessions.pop(feishu_session or '',None)
    response.delete_cookie('feishu_session',path='/api')
    return {'ok':True}
