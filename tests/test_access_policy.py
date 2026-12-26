import unittest
from backend.access_policy import Principal, Assignment, filter_rows

class AccessPolicyTest(unittest.TestCase):
    def setUp(self):
        self.user=Principal('tenant-a','user-a')
        self.rules=[Assignment('tenant-a','user-a','shop-a','美国','SKU-1'), Assignment('tenant-a','user-b','shop-a','美国','SKU-2'), Assignment('tenant-b','user-a','shop-b','美国','SKU-3')]
        self.rows=[{'shop':'shop-a','site':'美国','sku':'SKU-1'}, {'shop':'shop-a','site':'美国','sku':'SKU-2'}, {'shop':'shop-b','site':'美国','sku':'SKU-3'}, {'shop':'shop-a','site':'加拿大','sku':'SKU-1'}]
    def test_tenant_and_shop_site_sku_isolation(self):
        self.assertEqual(filter_rows(self.user,self.rules,self.rows,mapping_verified=True,sync_fresh=True),self.rows[:1])
    def test_unverified_or_stale_data_denies_access(self):
        self.assertEqual(filter_rows(self.user,self.rules,self.rows,mapping_verified=False,sync_fresh=True),[])
        self.assertEqual(filter_rows(self.user,self.rules,self.rows,mapping_verified=True,sync_fresh=False),[])
        self.assertEqual(filter_rows(Principal('tenant-a','user-a',False),self.rules,self.rows,mapping_verified=True,sync_fresh=True),[])

if __name__=='__main__': unittest.main()
