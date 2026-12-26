import unittest
from datetime import date
from backend.shipping import compare_channels, separate_countries

class ShippingComparisonTest(unittest.TestCase):
    def test_shared_route_can_be_edited_independently_by_country(self):
        original=[{'id':'a','name':'空运','sites':['美国','加拿大'],'min_days':10,'max_days':15}]
        split=separate_countries(original)
        self.assertEqual([c['sites'] for c in split],[['美国'],['加拿大']])
        split[0]['max_days']=20
        self.assertEqual(split[1]['max_days'],15)
        self.assertEqual(original[0]['max_days'],15)
        self.assertEqual(separate_countries(split),split)
    def test_window_safety_and_stockout_are_independent(self):
        item={'site':'美国'}
        result={'timeline':[1], 'safety_breach_date':'2026-01-20', 'shortage_date':'2026-01-30'}
        params={'receiving':5}
        channels=[{'id':'a','name':'空运','sites':['美国'],'min_days':10,'max_days':20},
                  {'id':'b','name':'海运','sites':['英国'],'min_days':40,'max_days':50}]
        options=compare_channels(item,result,params,channels,date(2026,1,1))
        self.assertEqual(len(options),1)
        self.assertEqual(options[0]['earliest_available'],'2026-01-16')
        self.assertEqual(options[0]['latest_available'],'2026-01-26')
        self.assertEqual((options[0]['safety_early'],options[0]['safety_late']),('赶得及','赶不及'))
        self.assertEqual((options[0]['shortage_early'],options[0]['shortage_late']),('赶得及','赶得及'))

    def test_missing_forecast_and_unseen_risk(self):
        channel={'id':'a','name':'空运','sites':['美国'],'min_days':10,'max_days':15}
        self.assertEqual(compare_channels({'site':'美国'},{},{'receiving':7},[channel]),[])
        option=compare_channels({'site':'美国'},{'timeline':[1],'safety_breach_date':None,'shortage_date':None},{'receiving':7},[channel],date(2026,1,1))[0]
        self.assertEqual(option['safety_late'],'规划期内未出现')

if __name__=='__main__': unittest.main()
