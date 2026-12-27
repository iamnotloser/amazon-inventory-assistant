"""Daily Feishu personal reminder; sends only when explicitly enabled."""
import json
import os
import uuid
from datetime import datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, HTTPRedirectHandler
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dotenv import dotenv_values
from sqlalchemy.exc import IntegrityError
from . import db

class ReminderError(Exception): pass
class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl): return None

def config():
    values = {**dotenv_values(Path(__file__).resolve().parent.parent / '.env'), **os.environ}
    return {k: values.get(k, '') for k in ('FEISHU_ENABLED','FEISHU_APP_ID','FEISHU_APP_SECRET','FEISHU_RECEIVE_OPEN_ID','FEISHU_REMINDER_TIME','FEISHU_TIMEZONE','FEISHU_APP_URL','FEISHU_TENANT_KEY')}

def status():
    c=config()
    missing=[label for key,label in [('FEISHU_APP_ID','应用 App ID'),('FEISHU_APP_SECRET','应用 App Secret'),('FEISHU_RECEIVE_OPEN_ID','接收人 Open ID')] if not c[key]]
    enabled=c['FEISHU_ENABLED'].strip().lower()=='true'
    with db.Session() as session:
        run=session.query(db.ReminderRun).order_by(db.ReminderRun.day.desc()).first()
        last={'day':run.day,'state':run.state,'detail':run.detail} if run else None
    return {'enabled':enabled,'configured':not missing,'missing':missing,'time':c['FEISHU_REMINDER_TIME'] or '09:00','timezone':c['FEISHU_TIMEZONE'] or 'Asia/Shanghai','last_run':last}

def make_message(rows, day, app_url=''):
    selected=[r for r in rows if r['result']['status'] in ('需立即关注','需要备货')]
    unknown=[r for r in rows if r['result']['status']=='数据待确认']
    lines=[f'【库存与补货每日提醒 · 模拟数据】{day}']
    if not selected: lines.append('今天暂无需要采购或发货的商品。')
    for r in selected:
        x=r['result']
        qty=lambda k: str(x[k]) if x.get(k) is not None else '待确认'
        lines.append(f"{r.get('shop','')}｜{r['sku']}｜{r['site']}｜{x['status']}\n建议采购：{qty('purchase_qty')} 件；建议发货：{qty('ship_qty')} 件\n发货时间：{x.get('ship_timing','待确认')} {x.get('ship_deadline') or ''}".strip('｜ '))
    if unknown: lines.append(f'另有 {len(unknown)} 条商品数据待确认，暂无法判断。')
    if app_url.startswith(('https://','http://')): lines.append(f'查看工作台：{app_url}')
    lines.append('以上为模拟数据与规则建议，请人工核对。')
    return '\n\n'.join(lines)

def post(path, data, token=None):
    headers={'Content-Type':'application/json; charset=utf-8'}
    if token: headers['Authorization']='Bearer '+token
    request=Request('https://open.feishu.cn'+path, data=json.dumps(data,ensure_ascii=False).encode('utf-8'), headers=headers,method='POST')
    try:
        with build_opener(NoRedirect).open(request,timeout=15) as response: payload=json.load(response)
    except (HTTPError,URLError,TimeoutError,OSError,ValueError): raise ReminderError('飞书接口连接失败，请检查应用配置或网络。') from None
    if payload.get('code') != 0: raise ReminderError('飞书接口拒绝请求，请检查应用权限和接收人。')
    return payload

def send_personal(c, text, day):
    token=post('/open-apis/auth/v3/tenant_access_token/internal',{'app_id':c['FEISHU_APP_ID'],'app_secret':c['FEISHU_APP_SECRET']}).get('tenant_access_token')
    if not token: raise ReminderError('飞书未返回应用访问凭证。')
    post('/open-apis/im/v1/messages?receive_id_type=open_id',{'receive_id':c['FEISHU_RECEIVE_OPEN_ID'],'msg_type':'text','content':json.dumps({'text':text},ensure_ascii=False),'uuid':str(uuid.uuid5(uuid.NAMESPACE_URL,'stockwise-reminder-'+day))},token)

def tick(rows, now=None, sender=send_personal):
    c=config()
    if c['FEISHU_ENABLED'].lower().strip()!='true' or not all(c[k] for k in ('FEISHU_APP_ID','FEISHU_APP_SECRET','FEISHU_RECEIVE_OPEN_ID')): return 'disabled'
    try:
        timezone=ZoneInfo(c['FEISHU_TIMEZONE'] or 'Asia/Shanghai')
        hour,minute=map(int,(c['FEISHU_REMINDER_TIME'] or '09:00').split(':'))
        if not (0<=hour<=23 and 0<=minute<=59): raise ValueError()
    except (ValueError,ZoneInfoNotFoundError): raise ReminderError('提醒时间或时区配置无效。') from None
    now=(now or datetime.now(timezone)).astimezone(timezone)
    if (now.hour,now.minute)<(hour,minute): return 'not_due'
    day=now.date().isoformat()
    try:
        with db.Session.begin() as session: session.add(db.ReminderRun(day=day,state='sending',detail=''))
    except IntegrityError: return 'already_attempted'
    try:
        sender(c,make_message(rows,day,c['FEISHU_APP_URL']),day)
    except Exception:
        with db.Session.begin() as session:
            run=session.get(db.ReminderRun,day);run.state='failed';run.detail='发送失败或状态不确定；为避免重复发送，需人工核查。'
        return 'failed'
    with db.Session.begin() as session:
        run=session.get(db.ReminderRun,day);run.state='sent';run.detail='飞书接口已接受请求'
    return 'sent'
