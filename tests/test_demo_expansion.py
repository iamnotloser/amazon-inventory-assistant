import unittest
from datetime import date
from backend.demo import add_missing_examples, seed, with_mock_logistics


class DemoExpansionTest(unittest.TestCase):
    def test_adds_five_shops_without_replacing_existing_rows(self):
        existing = {'items': [{**seed()[0], 'available': 987}]}
        updated, count = add_missing_examples(existing)
        self.assertEqual(count, 20)
        self.assertEqual(updated['items'][0]['available'], 987)
        self.assertEqual(len({row['shop'] for row in updated['items']}), 5)
        self.assertEqual(add_missing_examples(updated)[1], 0)
        self.assertEqual(len({(r['shop'], r['site'], r['sku']) for r in seed()}), len(seed()))

    def test_mock_dates_are_consistent_and_do_not_replace_existing_data(self):
        original=seed()[0]
        before=original['shipments'][0].copy()
        result=with_mock_logistics(original)
        shipment=result['shipments'][0]
        self.assertEqual(original['shipments'][0],before)
        self.assertEqual((date.fromisoformat(shipment['arrival_date'])-date.fromisoformat(shipment['ship_date'])).days,shipment['transit_days'])
        self.assertEqual((date.fromisoformat(shipment['available_date'])-date.fromisoformat(shipment['arrival_date'])).days,7)
        self.assertIn(shipment['shipping_method'],('海运','铁运','空运','卡航'))
        self.assertEqual(shipment['logistics_source'],'mock')
        partial={**original,'shipments':[{**before,'shipping_method':'实际渠道'}]}
        self.assertEqual(with_mock_logistics(partial)['shipments'],partial['shipments'])
        real={**original,'sku':'REAL-001'}
        self.assertEqual(with_mock_logistics(real),real)
        missing={**original,'shipments':[{'quantity':1,'status':'planned','available_date':None}]}
        self.assertEqual(with_mock_logistics(missing)['shipments'],missing['shipments'])


if __name__ == '__main__':
    unittest.main()
