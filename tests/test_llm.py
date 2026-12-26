import json
import unittest
from unittest.mock import patch
from backend.llm import AssistantError, ask_inventory

class Response:
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,*args): return json.dumps({'choices':[{'message':{'content':'模拟库存：60 件'}}]}).encode()

class LlmTest(unittest.TestCase):
    @patch('backend.llm.build_opener')
    @patch('backend.llm.dotenv_values',return_value={'LLM_API_KEY':'test-secret','LLM_BASE_URL':'https://example.test/v1','LLM_MODEL':'test-model'})
    def test_sends_only_selected_inventory_fields(self,config,opener):
        opener.return_value.open.return_value=Response()
        row={'sku':'A','name':'模拟商品','site':'美国','available':60,'local':0,'result':{'status':'正常','warnings':[],'timeline':[{'irrelevant':'not-sent'}]},'shipping_options':[]}
        self.assertIn('60',ask_inventory('库存多少', [row]))
        request=opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url,'https://example.test/v1/chat/completions')
        self.assertNotIn('not-sent',request.data.decode())
        self.assertNotIn('test-secret',request.data.decode())

    @patch('backend.llm.dotenv_values',return_value={'LLM_API_KEY':'test-secret','LLM_BASE_URL':'http://example.test','LLM_MODEL':'test-model'})
    def test_rejects_unencrypted_provider(self,config):
        with self.assertRaises(AssistantError): ask_inventory('库存',[])

if __name__=='__main__': unittest.main()
