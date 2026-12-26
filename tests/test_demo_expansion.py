import unittest
from backend.demo import add_missing_examples, seed


class DemoExpansionTest(unittest.TestCase):
    def test_adds_five_shops_without_replacing_existing_rows(self):
        existing = {'items': [{**seed()[0], 'available': 987}]}
        updated, count = add_missing_examples(existing)
        self.assertEqual(count, 20)
        self.assertEqual(updated['items'][0]['available'], 987)
        self.assertEqual(len({row['shop'] for row in updated['items']}), 5)
        self.assertEqual(add_missing_examples(updated)[1], 0)
        self.assertEqual(len({(r['shop'], r['site'], r['sku']) for r in seed()}), len(seed()))


if __name__ == '__main__':
    unittest.main()
