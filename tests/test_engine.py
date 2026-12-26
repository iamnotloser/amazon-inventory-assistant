import unittest
from datetime import date, timedelta
from backend.engine import forecast
from backend.demo import DEFAULTS
from backend.rules import resolve_params

class EngineTest(unittest.TestCase):
    def setUp(self):
        self.today=date(2026,1,1)
        self.item={'sku':'X','site':'美国','available':100,'local':48,'box_size':24,'sales':{'3':30,'7':70,'14':140,'30':300},'shipments':[]}
    def test_daily_shortage_and_boxes(self):
        r=forecast(self.item,DEFAULTS,self.today)
        self.assertEqual(r['daily'],10)
        self.assertEqual(r['coverage'],10)
        self.assertEqual(r['shortage_date'],'2026-01-12')
        self.assertEqual(r['ship_qty'],48)
        self.assertEqual(r['purchase_qty'] % 24,0)
        self.assertEqual(r['status'],'需立即关注')
    def test_planned_not_counted_confirmed_counted(self):
        self.item['shipments']=[{'status':'planned','quantity':200,'available_date':'2026-01-06'}]
        planned=forecast(self.item,DEFAULTS,self.today)
        self.item['shipments'][0]['status']='confirmed'
        confirmed=forecast(self.item,DEFAULTS,self.today)
        self.assertEqual(len(planned['excluded_shipments']),1)
        self.assertEqual(len(confirmed['counted_shipments']),1)
        self.assertGreater(confirmed['shortage_date'],planned['shortage_date'])
        self.assertLess(confirmed['purchase_qty'],planned['purchase_qty'])
    def test_missing_sales_never_guesses(self):
        self.item['sales']['30']=None
        r=forecast(self.item,DEFAULTS,self.today)
        self.assertEqual(r['status'],'数据待确认')
        self.assertNotIn('purchase_qty',r)
    def test_zero_sales_and_missing_box(self):
        self.item['sales']={str(p):0 for p in (3,7,14,30)}
        self.assertEqual(forecast(self.item,DEFAULTS,self.today)['status'],'数据待确认')
        self.item['sales']={'3':30,'7':70,'14':140,'30':300};self.item['box_size']=0
        self.assertIsNone(forecast(self.item,DEFAULTS,self.today)['ship_qty'])
    def test_parameter_change(self):
        a=forecast(self.item,DEFAULTS,self.today)
        b=forecast(self.item,{**DEFAULTS,'purchase':40},self.today)
        self.assertGreater(b['purchase_qty'],a['purchase_qty'])

    def test_ship_date_accounts_for_safety_and_lead_time(self):
        self.item['available']=700
        result=forecast(self.item,DEFAULTS,self.today)
        self.assertEqual(result['safety_breach_date'],'2026-03-06')
        self.assertEqual(result['ship_deadline'],'2026-01-18')
        self.assertEqual(result['ship_timing'],'建议最迟发货')
        urgent=forecast({**self.item,'available':100},DEFAULTS,self.today)
        self.assertEqual(urgent['ship_timing'],'已超过建议发货日期')
        no_stock=forecast({**self.item,'local':0},DEFAULTS,self.today)
        self.assertEqual(no_stock['ship_timing'],'暂无发货建议')
        self.assertIsNone(no_stock['ship_deadline'])

    def test_site_and_sku_overrides_are_independent(self):
        rules={'sites':{'美国':{'transport':55}},'skus':{'X':{'purchase':40}}}
        effective,sources=resolve_params(DEFAULTS,rules,self.item)
        self.assertEqual((effective['transport'],effective['purchase'],effective['safety']),(55,40,7))
        self.assertEqual((sources['transport'],sources['purchase'],sources['safety']),('站点：美国','SKU：X','全局默认'))
        self.assertEqual(forecast(self.item,effective,self.today)['purchase_lead'],102)
        canada,_=resolve_params(DEFAULTS,rules,{**self.item,'site':'加拿大'})
        self.assertEqual((canada['transport'],canada['purchase']),(40,40))
        other,_=resolve_params(DEFAULTS,rules,{**self.item,'sku':'OTHER'})
        self.assertEqual((other['transport'],other['purchase']),(55,25))

    def test_sku_takes_precedence_and_zero_is_valid(self):
        effective,sources=resolve_params(DEFAULTS,{'sites':{'美国':{'transport':55}},'skus':{'X':{'transport':0}}},self.item)
        self.assertEqual(effective['transport'],0)
        self.assertEqual(sources['transport'],'SKU：X')

    def test_site_specific_sku_does_not_leak_to_other_sites(self):
        rules={'sites':{'美国':{'transport':55}}, 'site_skus':{'美国':{'X':{'purchase':40}}}}
        us,sources=resolve_params(DEFAULTS,rules,self.item)
        canada,_=resolve_params(DEFAULTS,rules,{**self.item,'site':'加拿大'})
        other,_=resolve_params(DEFAULTS,rules,{**self.item,'sku':'OTHER'})
        self.assertEqual((us['purchase'],us['transport']),(40,55))
        self.assertEqual(sources['purchase'],'站点 + SKU：美国 / X')
        self.assertEqual((canada['purchase'],canada['transport']),(25,40))
        self.assertEqual((other['purchase'],other['transport']),(25,55))

if __name__=='__main__': unittest.main()
