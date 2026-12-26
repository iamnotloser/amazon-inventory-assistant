import time
import unittest
from unittest.mock import patch
from fastapi import HTTPException,Response
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from backend import db, multi_demo

class MultiDemoTest(unittest.TestCase):
    def setUp(self):
        self.engine,self.session=db.engine,db.Session
        db.engine=create_engine('sqlite:///:memory:');db.Session=sessionmaker(bind=db.engine);db.initialize()
        self.rows=[{'shop':'模拟店铺','site':'美国','sku':'DEMO-101','name':'A','available':1,'local':0,'result':{'status':'正常'}},{'shop':'模拟店铺','site':'美国','sku':'DEMO-102','name':'B','available':2,'local':0,'result':{'status':'正常'}}]
        multi_demo.SESSIONS.clear()
    def tearDown(self):
        multi_demo.SESSIONS.clear();db.engine.dispose();db.engine,db.Session=self.engine,self.session
    def test_scope_and_management_permissions(self):
        self.assertEqual([x['sku'] for x in multi_demo.scoped('alice',self.rows)],['DEMO-101'])
        self.assertEqual([x['sku'] for x in multi_demo.scoped('bob',self.rows)],['DEMO-102'])
        with self.assertRaises(HTTPException):multi_demo.principal(None)
        multi_demo.SESSIONS['bob-token']=('bob',time.time()+60)
        with self.assertRaises(HTTPException) as error:multi_demo.assignments('bob-token')
        self.assertEqual(error.exception.status_code,403)
    def test_agent_only_receives_scoped_rows(self):
        multi_demo.SESSIONS['alice-token']=('alice',time.time()+60)
        with patch('backend.multi_demo.rows_for',return_value=multi_demo.scoped('alice',self.rows)),patch('backend.multi_demo.ask_inventory',return_value='ok') as model:
            multi_demo.agent(multi_demo.Question(question='查询'), 'alice-token')
            self.assertEqual([x['sku'] for x in model.call_args.args[1]],['DEMO-101'])
    def test_logout_invalidates_session(self):
        multi_demo.SESSIONS['alice-token']=('alice',time.time()+60)
        multi_demo.logout(Response(),'alice-token')
        with self.assertRaises(HTTPException): multi_demo.principal('alice-token')

if __name__=='__main__': unittest.main()
