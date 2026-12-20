"""Independent four-direction pathfinding for a modelled pick-to-order warehouse."""
from collections import deque
from functools import lru_cache
import heapq, math, random, time
from dataclasses import dataclass

Cell=tuple[int,int]
ROWS,COLS=26,43
DOCK=(24,1)
PACK=(24,41)
RACK_COLS=tuple(range(4,40,5))
WALLS=frozenset((r,c+d) for c in RACK_COLS for d in (0,1) for r in range(3,23) if r not in (12,13))
FACES=tuple(sorted({(r,c-1) for r,c in WALLS if (r,c-1) not in WALLS}|{(r,c+1) for r,c in WALLS if (r,c+1) not in WALLS}))
# Each simulated picking face can hold eighteen SKU locations (not physical volume).
CAPACITY=18
CELL_METRES=1.5
def adjacent(p, blocked=WALLS):
    r,c=p
    for q in ((r-1,c),(r,c-1),(r,c+1),(r+1,c)):
        if 0<=q[0]<ROWS and 0<=q[1]<COLS and q not in blocked: yield q

@dataclass(frozen=True)
class Route:
    path: tuple
    expanded: int
    elapsed_ms: float
    @property
    def steps(self): return len(self.path)-1 if self.path else None

def shortest(start,goal,algorithm='astar',blocked=WALLS):
    """Heap-based Dijkstra or A*, admissible Manhattan heuristic, unit costs."""
    if algorithm not in ('astar','dijkstra'): raise ValueError('Invalid algorithm')
    t=time.perf_counter()
    if any(not (0<=p[0]<ROWS and 0<=p[1]<COLS) or p in blocked for p in (start,goal)):
        return Route((),0,(time.perf_counter()-t)*1000)
    h=lambda p: abs(p[0]-goal[0])+abs(p[1]-goal[1]) if algorithm=='astar' else 0
    frontier=[(h(start),0,start)]; best={start:0}; prev={}; expanded=0
    while frontier:
        _,distance,p=heapq.heappop(frontier)
        if distance!=best[p]:continue
        expanded+=1
        if p==goal:
            path=[goal]
            while path[-1]!=start:path.append(prev[path[-1]])
            return Route(tuple(reversed(path)),expanded,(time.perf_counter()-t)*1000)
        for q in adjacent(p,blocked):
            new=distance+1
            if new<best.get(q,math.inf):
                best[q]=new;prev[q]=p;heapq.heappush(frontier,(new+h(q),new,q))
    return Route((),expanded,(time.perf_counter()-t)*1000)

@lru_cache(maxsize=None)
def distances(start):
    """BFS distance matrix for the static unit-cost map, used in batch experiments."""
    dist={start:0}; queue=deque([start])
    while queue:
        p=queue.popleft()
        for q in adjacent(p):
            if q not in dist:dist[q]=dist[p]+1;queue.append(q)
    return dist

def ordered_slots():
    return [p for p in sorted(FACES,key=lambda p:(distances(DOCK)[p]+distances(PACK)[p],p)) for _ in range(CAPACITY)]

def assign(skus,policy,seed=218):
    """Assign identical initial slot footprint, preserving a common reserve for later arrivals."""
    if len(skus)>len(FACES)*CAPACITY:raise ValueError('Not enough pick slots')
    slots=ordered_slots()[:len(skus)]
    if policy=='random': random.Random(seed).shuffle(slots)
    elif policy!='demand':raise ValueError('Unknown slotting policy')
    return dict(zip(skus,slots))

def stop_sequence(skus,locations,policy):
    # Consolidate same pick face, then preserve first occurrence in invoice or choose nearest.
    pending=list(dict.fromkeys(locations[s] for s in skus))
    if policy=='invoice':return pending
    if policy!='nearest':raise ValueError('Unknown routing policy')
    sequence=[]; pos=DOCK
    while pending:
        nxt=min(pending,key=lambda p:(distances(pos)[p],p))
        sequence.append(nxt);pending.remove(nxt);pos=nxt
    return sequence

def batch_distance(skus,locations,policy):
    stops=stop_sequence(skus,locations,policy)
    points=[DOCK,*stops,PACK]
    return sum(distances(a)[b] for a,b in zip(points,points[1:])), len(stops)

def route_order(skus,locations,policy,algorithm,disruption=False):
    """Replan at a pre-existing-route midpoint when a selected next cell is blocked.
    This is one deterministic illustrative disruption, not a safety-rated controller.
    """
    stops=stop_sequence(skus,locations,policy)
    points=[DOCK,*stops,PACK]; pos=DOCK; history=[pos]; blocked=set(WALLS)
    expanded=0; runtime=0.; replans=0; event=None; failed=False
    for i,goal in enumerate(points[1:]):
        result=shortest(pos,goal,algorithm,frozenset(blocked));expanded+=result.expanded;runtime+=result.elapsed_ms
        if not result.path:failed=True;break
        if disruption and event is None and len(result.path)>=6:
            # Never block any stop, packing, or dispatch location.
            candidates=[j for j in range(2,len(result.path)-1) if result.path[j] not in points]
            if candidates:
                j=candidates[len(candidates)//2]; hazard=result.path[j]
                history.extend(result.path[1:j]);pos=history[-1];blocked.add(hazard)
                replans+=1; event={'cell':hazard,'at_step':len(history)-1}
                result=shortest(pos,goal,algorithm,frozenset(blocked));expanded+=result.expanded;runtime+=result.elapsed_ms
                if not result.path:failed=True;break
        history.extend(result.path[1:]);pos=goal
    return {'path':history,'distance_m':round((len(history)-1)*CELL_METRES,2),'expanded':expanded,'runtime_ms':round(runtime,3),'replans':replans,'event':event,'completed':not failed and pos==PACK,'stops':stops}
