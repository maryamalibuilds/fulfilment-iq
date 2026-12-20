import csv, gzip, json, sqlite3, unittest
from collections import Counter
from pathlib import Path
from run import simulate
ROOT=Path(__file__).resolve().parents[1]
class ResultsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.s=json.loads((ROOT/'results/summary.json').read_text())
    def test_quality_reconciliation(self):
        q=self.s['dataset']['quality']
        self.assertEqual(q['source_rows'],1067371)
        self.assertEqual(q['source_rows'],q['accepted_rows']+sum(v for k,v in q.items() if k.startswith('excluded_')))
        self.assertEqual(q['training_orders']+q['holdout_orders'],q['unique_orders'])
        self.assertEqual(self.s['coverage']['eligible_holdout_orders']+self.s['coverage']['excluded_unstocked_sku_orders'],q['holdout_orders'])
    def test_paired_sample(self):
        n=self.s['coverage']['eligible_holdout_orders'];counts=Counter();keys=set(); totals=Counter()
        csv_path=ROOT/'results/order_metrics.csv'
        reader=csv_path.open() if csv_path.exists() else gzip.open(csv_path.with_suffix('.csv.gz'),'rt',newline='')
        with reader as f:
            for row in csv.DictReader(f):
                key=(row['invoice'],row['slotting'],row['routing']);self.assertNotIn(key,keys);keys.add(key)
                self.assertGreaterEqual(row['date'],self.s['dataset']['cutoff'])
                counts[(row['slotting'],row['routing'])]+=1;totals[(row['slotting'],row['routing'])]+=float(row['distance_m'])
        self.assertEqual(len(counts),4);self.assertTrue(all(v==n for v in counts.values()))
        self.assertAlmostEqual(100*(1-totals['demand','nearest']/totals['random','invoice']),self.s['comparison']['distance_reduction_pct'],places=2)
    def test_order_simulator(self):
        o=self.s['demo_orders'][0]
        for alg in ('astar','dijkstra'):
            for disruption in (True,False):
                x=simulate(self.s,{'invoice':o['invoice'],'slotting':'demand','routing':'nearest','algorithm':alg,'disruption':disruption})
                self.assertGreater(len(x['path']),1);self.assertEqual(x['order']['invoice'],o['invoice'])
        with self.assertRaises(ValueError):simulate(self.s,{'invoice':'invalid'})
    @unittest.skipUnless((ROOT/'data/warehouse.sqlite').exists(),'Rebuild database for SQL checks')
    def test_database(self):
        with sqlite3.connect(ROOT/'data/warehouse.sqlite') as c:
            q=self.s['dataset']['quality'];self.assertEqual(c.execute('SELECT COUNT(*) FROM orders').fetchone()[0],q['unique_orders'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM order_lines').fetchone()[0],q['unique_order_sku_pairs'])
            self.assertEqual(c.execute('SELECT COUNT(*) FROM simulation_results').fetchone()[0],self.s['coverage']['eligible_holdout_orders']*4)
            self.assertEqual(c.execute('PRAGMA integrity_check').fetchone()[0],'ok')
if __name__=='__main__':unittest.main()
