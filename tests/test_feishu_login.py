import time
import unittest
from unittest.mock import MagicMock,patch
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend import db,feishu_login as login

class FeishuLoginTest(unittest.TestCase):
    def setUp(self):
        self.engine,self.session=db.engine,db.Session
        db.engine=create_engine('sqlite:///:memory:');db.Session=sessionmaker(bind=db.engine);db.initialize()
        login.flows.clear();login.sessions.clear()
        self.config={'FEISHU_APP_ID':'app','FEISHU_APP_SECRET':'secret','FEISHU_ADMIN_OPEN_ID':'admin','FEISHU_REDIRECT_URI':'http://127.0.0.1:3100/api/auth/callback'}
    def tearDown(self):
        login.flows.clear();login.sessions.clear();db.engine.dispose();db.engine,db.Session=self.engine,self.session
    @patch('backend.feishu_login.settings')
    def test_state_is_required_and_single_use(self,settings):
        settings.return_value=self.config
        login.flows['flow']={'state':'correct','verifier':'v','expires':time.time()+30}
        with self.assertRaises(HTTPException):login.callback('code','wrong','flow')
        with self.assertRaises(HTTPException):login.callback('code','correct','flow')
    @patch('backend.feishu_login.OAuth2Client')
    @patch('backend.feishu_login.settings')
    def test_only_verified_admin_can_bind_tenant(self,settings,factory):
        settings.return_value=self.config
        client=factory.return_value.__enter__.return_value
        client.fetch_token.return_value={'access_token':'token'}
        client.get.return_value.json.return_value={'code':0,'data':{'open_id':'other','tenant_key':'tenant'}}
        login.flows['one']={'state':'s','verifier':'v','expires':time.time()+30}
        with self.assertRaises(HTTPException):login.callback('code','s','one')
        self.assertIsNone(db.read('feishu_trusted_tenant'))
        client.get.return_value.json.return_value={'code':0,'data':{'open_id':'admin','tenant_key':'tenant'}}
        login.flows['two']={'state':'s','verifier':'v','expires':time.time()+30}
        response=login.callback('code','s','two')
        self.assertEqual(response.status_code,303)
        self.assertEqual(db.read('feishu_trusted_tenant'),{'tenant':'tenant'})
        self.assertEqual(len(login.sessions),1)

if __name__=='__main__':unittest.main()
