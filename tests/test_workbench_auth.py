import time
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend import db, feishu_login
from backend.main import app

class WorkbenchAuthTest(unittest.TestCase):
    def setUp(self):
        self.engine,self.session=db.engine,db.Session
        db.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool);db.Session=sessionmaker(bind=db.engine);db.initialize()
        db.write('feishu_trusted_tenant',{'tenant':'t'})
        db.write('feishu_users',{'admin':{'tenant':'t','name':'管理员'},'alice':{'tenant':'t','name':'员工'}})
        db.write('feishu_assignments',{'t|alice':[{'shop':'模拟店铺','site':'美国','sku':'DEMO-101'}]})
        feishu_login.sessions.clear();feishu_login.sessions.update({'admin-token':{'open_id':'admin','tenant':'t','admin':True,'expires':time.time()+60},'alice-token':{'open_id':'alice','tenant':'t','admin':False,'expires':time.time()+60}})
        self.settings=patch('backend.authorization.settings',return_value={'FEISHU_ADMIN_OPEN_ID':'admin'});self.settings.start()
        self.client=TestClient(app);self.client.__enter__()
    def tearDown(self):
        self.client.__exit__(None,None,None);self.settings.stop();feishu_login.sessions.clear();db.engine.dispose();db.engine,db.Session=self.engine,self.session
    def login(self,token):self.client.cookies.set('feishu_session',token,path='/api')
    def test_anonymous_and_legacy_bypass_rejected(self):
        self.assertEqual(self.client.get('/api/items').status_code,401)
        self.assertEqual(self.client.get('/api/multi-demo/items').status_code,404)
    def test_user_scope_applies_to_list_detail_and_model(self):
        self.login('alice-token')
        rows=self.client.get('/api/items').json()['items'];self.assertEqual([(r['site'],r['sku']) for r in rows],[('美国','DEMO-101')])
        self.assertEqual(self.client.get('/api/items/DEMO-102/美国').status_code,404)
        self.assertEqual(self.client.get('/api/rules').status_code,403)
        with patch('backend.main.ask_inventory',return_value='ok') as model:
            response=self.client.post('/api/agent',json={'question':'库存'},headers={'origin':'http://127.0.0.1:3100'})
        self.assertEqual(response.status_code,200);self.assertEqual([r['sku'] for r in model.call_args.args[1]],['DEMO-101'])
        self.assertEqual(self.client.post('/api/agent',json={'question':'库存'},headers={'origin':'http://evil.test'}).status_code,403)
        self.assertEqual(self.client.get('/api/reminder').status_code,200)
        self.assertTrue(all(row['sku']=='DEMO-101' and row['site']=='美国' for row in self.client.get('/api/reminder').json()['items']))
    def test_admin_and_assignment_revocation(self):
        self.login('admin-token')
        self.assertGreater(len(self.client.get('/api/items').json()['items']),1)
        response=self.client.put('/api/access/assignments',json={'open_id':'alice','items':[]},headers={'origin':'http://127.0.0.1:3100'})
        self.assertEqual(response.status_code,200)
        self.client.cookies.clear();self.login('alice-token')
        self.assertEqual(self.client.get('/api/items').json()['items'],[])
    def test_cross_tenant_member_cannot_be_assigned(self):
        self.login('admin-token')
        db.write('feishu_users',{'outsider':{'tenant':'other','name':'其他企业成员'}})
        response=self.client.put('/api/access/assignments',json={'open_id':'outsider','items':[]},headers={'origin':'http://127.0.0.1:3100'})
        self.assertEqual(response.status_code,400)

if __name__=='__main__':unittest.main()
