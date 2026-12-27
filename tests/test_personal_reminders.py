import unittest
from datetime import datetime
from unittest.mock import patch
from zoneinfo import ZoneInfo
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend import db
from backend.personal_reminders import process_due, setting_for


class PersonalReminderTest(unittest.TestCase):
    def setUp(self):
        self.old_engine, self.old_session = db.engine, db.Session
        db.engine = create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        db.Session = sessionmaker(bind=db.engine); db.initialize()
        db.write('feishu_trusted_tenant',{'tenant':'t'})
        db.write('feishu_users',{'alice':{'tenant':'t','role':'user'},'bob':{'tenant':'t','role':'user'},'other':{'tenant':'other','role':'user'}})
        db.write('feishu_assignments',{'t|alice':[{'shop':'A','site':'美国','sku':'ONE'}], 't|bob':[{'shop':'B','site':'英国','sku':'TWO'}]})
        with db.Session.begin() as session:
            session.add_all([db.PersonalReminderSetting(tenant='t',open_id='alice',enabled=True,time='09:00'),
                             db.PersonalReminderSetting(tenant='t',open_id='bob',enabled=True,time='10:00'),
                             db.PersonalReminderSetting(tenant='other',open_id='other',enabled=True,time='09:00')])
        def row(shop, site, sku):
            return {'shop':shop,'site':site,'sku':sku,'result':{'status':'需立即关注','ship_qty':24,'purchase_qty':48}}
        self.rows=[row('A','美国','ONE'),row('B','英国','TWO')]
        self.config=patch('backend.personal_reminders.config',return_value={'FEISHU_APP_ID':'app','FEISHU_APP_SECRET':'secret','FEISHU_APP_URL':''})
        self.config.start()

    def tearDown(self):
        self.config.stop(); db.engine.dispose(); db.engine,db.Session=self.old_engine,self.old_session

    def test_legacy_reminders_fail_closed_during_workspace_migration(self):
        sent=[]
        result=process_due(self.rows,datetime(2026,1,1,12,0,tzinfo=ZoneInfo('Asia/Shanghai')),lambda *args:sent.append(args))
        self.assertEqual(result['state'],'workspace_migration_pending')
        self.assertEqual(sent,[])
