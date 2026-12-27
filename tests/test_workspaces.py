import time
import unittest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from backend import db, feishu_login
from backend.main import app

class WorkspaceIsolationTest(unittest.TestCase):
    def setUp(self):
        self.old_engine,self.old_session=db.engine,db.Session
        db.engine=create_engine('sqlite://',connect_args={'check_same_thread':False},poolclass=StaticPool)
        db.Session=sessionmaker(bind=db.engine);db.initialize()
        feishu_login.sessions.clear()
        for uid in ('owner_a','owner_b','employee','outsider'):
            feishu_login.sessions[uid]={'open_id':uid,'tenant':'t','expires':time.time()+600}
        self.client=TestClient(app);self.client.__enter__()
        self.headers={'origin':'http://127.0.0.1:3100'}
    def tearDown(self):
        self.client.__exit__(None,None,None);feishu_login.sessions.clear();db.engine.dispose();db.engine,db.Session=self.old_engine,self.old_session
    def login(self,uid):
        self.client.cookies.clear();self.client.cookies.set('feishu_session',uid,path='/api')
    def post(self,path,body): return self.client.post(path,json=body,headers=self.headers)
    def put(self,path,body): return self.client.put(path,json=body,headers=self.headers)
    def test_workspace_invitation_and_isolation(self):
        self.login('owner_a')
        a=self.post('/api/workspaces',{'name':'A'}).json()['workspace_id']
        token=self.post('/api/workspaces/invite',{}).json()['token']
        self.assertEqual(self.put('/api/params',{'purchase':13,'transport':40,'receiving':7,'safety':7,'target_days':30,'horizon':120}).status_code,200)
        self.login('owner_b')
        b=self.post('/api/workspaces',{'name':'B'}).json()['workspace_id']
        self.assertNotEqual(a,b)
        self.assertEqual(self.client.get('/api/params').json()['purchase'],25)
        self.assertEqual(self.post('/api/workspaces/switch',{'workspace_id':a}).status_code,403)
        self.assertEqual(self.put('/api/access/assignments',{'open_id':'employee','items':[]}).status_code,404)
        self.assertEqual(self.put('/api/access/role',{'open_id':'owner_a','role':'user'}).status_code,404)
        self.assertEqual(self.client.get('/api/access/users').json()['users'],[])
        self.login('employee')
        self.assertEqual(self.client.get('/api/items').status_code,403)
        self.assertEqual(self.post('/api/workspaces/join',{'token':token}).status_code,200)
        self.assertEqual(self.client.get('/api/items').json()['items'],[])
        self.assertEqual(self.client.get('/api/access/users').status_code,403)
        self.assertEqual(self.put('/api/params',{'purchase':1,'transport':40,'receiving':7,'safety':7,'target_days':30,'horizon':120}).status_code,403)
        self.assertEqual(self.client.get('/api/params').json()['purchase'],13)
        self.assertEqual(self.post('/api/workspaces/invite',{}).status_code,403)
        self.assertEqual(self.post('/api/workspaces/switch',{'workspace_id':b}).status_code,403)
        self.login('outsider')
        self.assertEqual(self.post('/api/workspaces/join',{'token':token}).status_code,400)
        self.login('owner_a')
        self.assertEqual(self.put('/api/access/assignments',{'open_id':'employee','items':[{'shop':'模拟店铺','site':'美国','sku':'DEMO-101'}]}).status_code,200)
        self.login('employee')
        self.assertEqual([r['sku'] for r in self.client.get('/api/items').json()['items']],['DEMO-101'])
