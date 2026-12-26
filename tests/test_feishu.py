import unittest
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend import db
from backend.feishu import make_message, send_personal, tick

class ReminderTest(unittest.TestCase):
    def setUp(self):
        self.old_engine,self.old_session=db.engine,db.Session
        db.engine=create_engine('sqlite:///:memory:')
        db.Session=sessionmaker(bind=db.engine)
        db.initialize()
        self.config={'FEISHU_ENABLED':'true','FEISHU_APP_ID':'test','FEISHU_APP_SECRET':'test','FEISHU_RECEIVE_OPEN_ID':'test','FEISHU_REMINDER_TIME':'09:00','FEISHU_TIMEZONE':'Asia/Shanghai','FEISHU_APP_URL':''}
        self.rows=[{'sku':'A','site':'美国','result':{'status':'需立即关注','ship_qty':24,'purchase_qty':48,'ship_timing':'建议今天发货'}}]
    def tearDown(self):
        db.engine.dispose()
        db.engine,db.Session=self.old_engine,self.old_session
    def test_due_once_and_no_send_before_time(self):
        sent=[]
        with patch('backend.feishu.config',return_value=self.config):
            self.assertEqual(tick(self.rows,datetime(2026,1,1,8,59,tzinfo=ZoneInfo('Asia/Shanghai')),lambda *x:sent.append(x)),'not_due')
            self.assertEqual(tick(self.rows,datetime(2026,1,1,9,0,tzinfo=ZoneInfo('Asia/Shanghai')),lambda *x:sent.append(x)),'sent')
            self.assertEqual(tick(self.rows,datetime(2026,1,1,10,0,tzinfo=ZoneInfo('Asia/Shanghai')),lambda *x:sent.append(x)),'already_attempted')
        self.assertEqual(len(sent),1)
        self.assertIn('建议发货：24 件',sent[0][1])
    def test_failure_not_retried_automatically(self):
        def fail(*args): raise OSError('failed')
        with patch('backend.feishu.config',return_value=self.config):
            now=datetime(2026,1,1,9,0,tzinfo=ZoneInfo('Asia/Shanghai'))
            self.assertEqual(tick(self.rows,now,fail),'failed')
            self.assertEqual(tick(self.rows,now,fail),'already_attempted')
    def test_no_need_and_data_gap(self):
        text=make_message([{'result':{'status':'数据待确认'}}],'2026-01-01')
        self.assertIn('暂无需要',text)
        self.assertIn('1 条商品数据待确认',text)
    @patch('backend.feishu.post')
    def test_personal_send_uses_app_token_and_open_id(self,post):
        post.side_effect=[{'tenant_access_token':'token'},{}]
        send_personal(self.config,'测试消息','2026-01-01')
        self.assertEqual(post.call_count,2)
        args=post.call_args.args
        self.assertIn('receive_id_type=open_id',args[0])
        self.assertEqual(args[1]['receive_id'],self.config['FEISHU_RECEIVE_OPEN_ID'])
        self.assertEqual(args[2],'token')
