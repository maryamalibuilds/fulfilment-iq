import itertools,random,unittest
from warehouse.routing import *
class RoutingTests(unittest.TestCase):
    def test_capacity(self):
        skus=[str(i) for i in range(len(FACES)*CAPACITY)]
        for policy in ('random','demand'):
            x=assign(skus,policy)
            from collections import Counter
            self.assertEqual(len(x),len(skus))
            self.assertEqual(max(Counter(x.values()).values()),CAPACITY)
            self.assertFalse(set(x.values()) & WALLS)
    def test_astar_and_dijkstra_match_independent_bfs(self):
        rng=random.Random(721)
        for _ in range(50):
            a,b=rng.sample(list(FACES),2)
            for algorithm in ['astar','dijkstra']:
                route=shortest(a,b,algorithm)
                self.assertEqual(route.steps,distances(a)[b])
                self.assertEqual(route.path[0],a);self.assertEqual(route.path[-1],b)
                self.assertTrue(all(y in adjacent(x) for x,y in zip(route.path,route.path[1:])))
    def test_invalid_endpoints(self):
        self.assertEqual(shortest((-1,0),PACK).path,())
        self.assertEqual(shortest(next(iter(WALLS)),DOCK).path,())
        self.assertEqual(shortest(DOCK,DOCK).steps,0)
        with self.assertRaises(ValueError):shortest(DOCK,PACK,'fake')
    def test_pick_sequence(self):
        locs=assign(['b','c','d','e','f','g'],'random')
        for mode in ['invoice','nearest']:
            seq=stop_sequence(list(locs),locs,mode)
            self.assertEqual(set(seq),set(locs.values()));self.assertEqual(len(seq),len(set(seq)))
            steps,_=batch_distance(list(locs),locs,mode);result=route_order(list(locs),locs,mode,'astar')
            self.assertTrue(result['completed']);self.assertAlmostEqual(result['distance_m'],steps*CELL_METRES)
    def test_replan(self):
        locs=assign([str(i) for i in range(1000)],'random')
        result=route_order(['1','2','3','4'],locs,'nearest','astar',True)
        self.assertIsNotNone(result['event']);self.assertEqual(result['replans'],1)
        h=result['event'];self.assertNotIn(h['cell'],result['path'][h['at_step']:])
        self.assertTrue(all(p not in WALLS for p in result['path']))
        self.assertTrue(all(y in adjacent(x) for x,y in zip(result['path'],result['path'][1:])))
    def test_blocked_no_route(self):
        blocked=frozenset(set(WALLS)|set(adjacent(DOCK)))
        self.assertFalse(shortest(DOCK,PACK,'astar',blocked).path)
if __name__=='__main__':unittest.main()
