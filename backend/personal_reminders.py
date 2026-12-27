"""Per-employee reminders. Persist a claim before attempting a Feishu send."""
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from sqlalchemy.exc import IntegrityError
from . import db
from .authorization import authorized_rows
from .feishu import config, make_message, send_personal

ZONE = ZoneInfo('Asia/Shanghai')

def setting_for(tenant, open_id):
    with db.Session() as session:
        setting = session.get(db.PersonalReminderSetting, (tenant, open_id))
        run = (session.query(db.PersonalReminderRun).filter_by(tenant=tenant, open_id=open_id)
               .order_by(db.PersonalReminderRun.day.desc()).first())
        last = {'day':run.day, 'state':run.state, 'detail':run.detail} if run else None
        return {'enabled':setting.enabled if setting else False, 'time':setting.time if setting else '09:00',
                'timezone':'Asia/Shanghai', 'last_run':last}

def scheduler_active(now=None):
    record = db.read('personal_reminder_scheduler', {})
    try:
        at = datetime.fromisoformat(record['heartbeat'])
        age = ((now or datetime.now(timezone.utc)) - at).total_seconds()
        return 0 <= age < 120
    except (KeyError, TypeError, ValueError):
        return False

def process_due(rows, now=None, sender=send_personal):
    # Legacy reminders lack workspace identifiers; fail closed until migrated.
    return {'state':'workspace_migration_pending', 'attempted':0}

def legacy_process_due(rows, now=None, sender=send_personal):
    current = (now or datetime.now(ZONE)).astimezone(ZONE)
    c = config()
    if not c['FEISHU_APP_ID'] or not c['FEISHU_APP_SECRET']:
        return {'state':'missing_credentials', 'attempted':0}
    trusted = c.get('FEISHU_TENANT_KEY') or (db.read('feishu_trusted_tenant', {}) or {}).get('tenant')
    users = db.read('feishu_users', {})
    with db.Session() as session:
        settings = [(s.tenant, s.open_id, s.time) for s in session.query(db.PersonalReminderSetting).filter_by(enabled=True).all()]
    attempted = 0
    for tenant, uid, send_time in settings:
        if not trusted or tenant != trusted or users.get(uid, {}).get('tenant') != tenant:
            continue
        try:
            hour, minute = map(int, send_time.split(':'))
            if not (0 <= hour <= 23 and 0 <= minute <= 59): continue
        except (ValueError, AttributeError):
            continue
        if (current.hour, current.minute) < (hour, minute): continue
        is_admin = users.get(uid, {}).get('role', 'user') == 'admin'
        scoped = authorized_rows({'tenant':tenant, 'open_id':uid, 'admin':is_admin}, rows)
        if not scoped: continue
        day = current.date().isoformat()
        try:
            with db.Session.begin() as session:
                session.add(db.PersonalReminderRun(tenant=tenant,open_id=uid,day=day,state='sending',detail=''))
        except IntegrityError:
            continue
        attempted += 1
        try:
            latest = setting_for(tenant, uid)
            current_users = db.read('feishu_users', {})
            current_admin = current_users.get(uid, {}).get('role', 'user') == 'admin'
            scoped = authorized_rows({'tenant':tenant, 'open_id':uid, 'admin':current_admin}, rows)
            current_trusted = config().get('FEISHU_TENANT_KEY') or (db.read('feishu_trusted_tenant', {}) or {}).get('tenant')
            if not latest['enabled'] or not scoped or current_trusted != tenant or current_users.get(uid, {}).get('tenant') != tenant:
                state, detail = 'skipped', '提醒已关闭或没有可见商品'
            else:
                recipient = {**c, 'FEISHU_RECEIVE_OPEN_ID':uid}
                sender(recipient, make_message(scoped, day, c['FEISHU_APP_URL']), f'{tenant}|{uid}|{day}')
                state, detail = 'sent', '飞书接口已接受请求'
        except Exception:
            state, detail = 'failed', '发送失败或状态不确定，请人工核查；当天不会自动重发'
        with db.Session.begin() as session:
            run = session.get(db.PersonalReminderRun, (tenant, uid, day))
            run.state, run.detail = state, detail
    return {'state':'ok', 'attempted':attempted}
