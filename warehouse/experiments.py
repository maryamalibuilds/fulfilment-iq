"""Leakage-safe holdout evaluation with a factorial comparison and paired estimates."""
import argparse, csv, json, math, random, sqlite3, statistics as stats
from collections import defaultdict,Counter
from pathlib import Path
from .routing import *
ROOT=Path(__file__).resolve().parents[1]
SKU_COUNT=len(FACES)*CAPACITY
SPEED_MPS=1.2
PICK_SECONDS_PER_UNIT=2.5
STOP_SECONDS=9
FIXED_SECONDS=30
LABOUR_AED_HOUR=35
POLICIES=[('random','invoice','Random storage / invoice order'),('random','nearest','Random storage / nearest stop'),('demand','invoice','Demand slotting / invoice order'),('demand','nearest','Demand slotting / nearest stop')]
def quantile(values,p):
    a=sorted(values);return a[min(len(a)-1, max(0,math.ceil(p*len(a))-1))]
def mean(a):return round(stats.mean(a),3)
def write_csv(path,rows):
    with path.open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
def secs(distance,units,stops,speed=SPEED_MPS):
    return distance/speed+units*PICK_SECONDS_PER_UNIT+stops*STOP_SECONDS+FIXED_SECONDS
def connect(path):
    con=sqlite3.connect(path);con.row_factory=sqlite3.Row;return con
def collect(con):
    metadata={r['key']:json.loads(r['value']) for r in con.execute('SELECT key,value FROM metadata')}
    cutoff=metadata['cutoff']
    sku_rows=list(con.execute('SELECT l.sku, p.description,COUNT(*) AS frequency,SUM(l.quantity) AS units FROM order_lines l JOIN orders o USING(invoice) JOIN products p USING(sku) WHERE ordered_at<? GROUP BY l.sku ORDER BY frequency DESC,l.sku LIMIT ?', (cutoff,SKU_COUNT)))
    skus=[r['sku'] for r in sku_rows]; allowed=set(skus)
    # One pass over holdout; retain only whole orders covered by the fixed slotting catalogue.
    grouped=defaultdict(list); dates={}
    for r in con.execute('SELECT o.invoice,o.ordered_at,l.sku,l.quantity FROM orders o JOIN order_lines l USING(invoice) WHERE ordered_at>=? ORDER BY o.invoice,l.first_row,l.sku',(cutoff,)):
        grouped[r['invoice']].append((r['sku'],r['quantity'])); dates[r['invoice']]=r['ordered_at']
    orders=[]; coverage=Counter()
    for inv,lines in grouped.items():
        coverage['holdout_order_lines']+=len(lines);coverage['covered_order_lines']+=sum(s in allowed for s,q in lines)
        if all(s in allowed for s,q in lines):coverage['training_catalogue_only_orders']+=1
        else:coverage['cold_start_orders']+=1
        orders.append({'invoice':inv,'month':dates[inv][:7],'date':dates[inv][:10],'timestamp':dates[inv],'skus':[s for s,q in lines],'units':sum(q for s,q in lines),'lines':len(lines)})
    orders.sort(key=lambda o:(o['timestamp'],o['invoice']))
    return metadata,sku_rows,skus,orders,dict(coverage)
def main(db=ROOT/'data/warehouse.sqlite',output=ROOT/'results'):
    output.mkdir(parents=True,exist_ok=True)
    with connect(db) as con:
        metadata,sku_rows,skus,orders,coverage=collect(con)
        if not orders:raise RuntimeError('No eligible holdout orders')
        locs={'random':assign(skus,'random'),'demand':assign(skus,'demand')}
        # Shared spare locations are fixed before holdout. New SKUs receive the next reserved slot on first arrival.
        reserve=iter(ordered_slots()[len(skus):]); cold_locations={}; omitted=0
        raw=[]; by_strategy=defaultdict(list); monthly=defaultdict(list)
        for i,order in enumerate(orders):
            for sku in order['skus']:
                if sku not in locs['demand']:
                    slot=next(reserve,None)
                    if slot is None: raise RuntimeError('Fixed reserve exhausted; do not silently drop demand')
                    cold_locations[sku]=slot
                    for location_map in locs.values():location_map[sku]=slot
            for a,b,label in POLICIES:
                steps,stops=batch_distance(order['skus'],locs[a],b)
                dist=steps*CELL_METRES; seconds=secs(dist,order['units'],stops)
                record={'invoice':order['invoice'],'date':order['date'],'slotting':a,'routing':b,'order_lines':order['lines'],'units':order['units'],'pick_faces':stops,'distance_m':dist,'estimated_seconds':round(seconds,3)}
                by_strategy[(a,b)].append(record);monthly[(order['month'],a,b)].append(dist);raw.append(record)
            if i%2500==0:print('Evaluated orders',i,flush=True)
        n=len(orders)
        baseline=by_strategy[('random','invoice')]; candidate=by_strategy[('demand','nearest')]
        summary=[]
        for a,b,label in POLICIES:
            records=by_strategy[a,b];ds=[r['distance_m'] for r in records];ts=[r['estimated_seconds'] for r in records]
            summary.append({'slotting':a,'routing':b,'label':label,'orders':n,'avg_distance_m':mean(ds),'median_distance_m':round(stats.median(ds),2),'p95_distance_m':quantile(ds,.95),'total_distance_km':round(sum(ds)/1000,3),'avg_estimated_minutes':round(stats.mean(ts)/60,3),'total_estimated_hours':round(sum(ts)/3600,3),'avg_pick_faces':mean([r['pick_faces'] for r in records]),'estimated_orders_per_active_hour':round(n/(sum(ts)/3600),3)})
        pairs=[a['distance_m']-b['distance_m'] for a,b in zip(baseline,candidate)]
        total_saved=sum(pairs); saved_hours=sum(a['estimated_seconds']-b['estimated_seconds'] for a,b in zip(baseline,candidate))/3600
        # Cluster bootstrap by day respects some within-day demand dependence; not population inference.
        day=defaultdict(list)
        for o,x in zip(orders,pairs):day[o['date']].append(x)
        rng=random.Random(218);blocks=list(day.values()); block_sums=[(sum(v),len(v)) for v in blocks]
        boot=[]
        for _ in range(1000):
            picks=rng.choices(block_sums,k=len(block_sums));boot.append(sum(s for s,k in picks)/sum(k for s,k in picks))
        nearest_baseline=by_strategy[('random','nearest')]; nearest_total=sum(r['distance_m'] for r in nearest_baseline); opt_total=sum(r['distance_m'] for r in candidate)
        comparisons={'slotting_with_nearest_reduction_pct':round(100*(1-opt_total/nearest_total),2),'distance_saved_km':round(total_saved/1000,3),'distance_reduction_pct':round(total_saved/sum(r['distance_m'] for r in baseline)*100,2),'mean_distance_savings_m':mean(pairs),'mean_savings_bootstrap_interval_m':[round(quantile(boot,.025),2),round(quantile(boot,.975),2)],'estimated_active_hours_saved':round(saved_hours,2),'estimated_labour_equivalent_aed':round(saved_hours*LABOUR_AED_HOUR,2),'improved_orders':sum(x>0 for x in pairs),'worse_orders':sum(x<0 for x in pairs),'unchanged_orders':sum(x==0 for x in pairs)}
        # Sensitivity to the arbitrary random storage baseline: same reserve and invoice set, same nearest rule.
        robustness=[]
        for seed in (218,731,2027):
            alternative=assign(skus,'random',seed);alternative.update(cold_locations)
            distances_nearest=[batch_distance(o['skus'],alternative,'nearest')[0]*CELL_METRES for o in orders]
            robustness.append({'random_seed':seed,'random_nearest_mean_m':mean(distances_nearest),'demand_nearest_mean_m':summary[3]['avg_distance_m'],'reduction_pct':round(100*(1-opt_total/sum(distances_nearest)),2)})
        # Test exact search algorithms on the same 180 source/goal pairs.
        rng=random.Random(692); legs=[rng.sample(list(FACES),2) for _ in range(180)]
        algorithms=[]
        for start,goal in legs:
            ref=shortest(start,goal,'dijkstra'); alt=shortest(start,goal,'astar')
            assert ref.steps==alt.steps
            for alg,r in [('dijkstra',ref),('astar',alt)]:
                algorithms.append({'algorithm':alg,'start':str(start),'goal':str(goal),'steps':r.steps,'nodes_expanded':r.expanded,'runtime_ms':round(r.elapsed_ms,6),'optimal':True})
        benchmark=[]
        for alg in ['dijkstra','astar']:
            d=[r for r in algorithms if r['algorithm']==alg];benchmark.append({'algorithm':alg,'pairs':len(d),'avg_nodes_expanded':mean([r['nodes_expanded'] for r in d]),'median_runtime_ms':round(stats.median([r['runtime_ms'] for r in d]),5),'all_optimal':all(r['optimal'] for r in d)})
        # Sensitivity: active time savings under alternative speed and labour rate assumptions.
        sensitivity=[]
        stops_saved=sum(a['pick_faces']-b['pick_faces'] for a,b in zip(baseline,candidate))
        for speed in (.8,1.2,1.6):
            hrs=(total_saved/speed+stops_saved*STOP_SECONDS)/3600
            for wage in (25,35,50):sensitivity.append({'speed_mps':speed,'labour_aed_hour':wage,'hours_saved':round(hrs,2),'labour_equivalent_aed':round(hrs*wage,2)})
        trend=[]
        for (month,a,b),values in sorted(monthly.items()):
            trend.append({'month':month,'slotting':a,'routing':b,'orders':len(values),'avg_distance_m':mean(values)})
        # Real held-out order IDs for simulator, stratified by size; identifiers are public invoice IDs, not customer IDs.
        samples=[]
        for lo,hi in [(2,5),(6,12),(13,25),(26,65)]:
            group=[o for o in orders if lo<=o['lines']<=hi]
            if group:samples.extend(rng.sample(group,min(5,len(group))))
        demos=[]
        for o in samples:
            demo={k:v for k,v in o.items() if k!='skus'};demo['skus']=o['skus'];demos.append(demo)
        top=[{'sku':r['sku'],'description':r['description'],'training_order_frequency':r['frequency'],'units':r['units'],'demand_cell':locs['demand'][r['sku']]} for r in sku_rows[:25]]
        result={'dataset':metadata,'coverage':{'eligible_holdout_orders':n,**coverage,'catalogue_skus':len(skus),'cold_start_skus':len(cold_locations),'excluded_unstocked_sku_orders':omitted,'warehouse_pick_faces':len(FACES),'capacity_per_face':CAPACITY,'holdout_coverage_pct':round(n/metadata['quality']['holdout_orders']*100,2),'initial_catalogue_only_pct':round(coverage.get('training_catalogue_only_orders',0)/n*100,2)},'assumptions':{'cell_metres':CELL_METRES,'speed_mps':SPEED_MPS,'seconds_per_unit':PICK_SECONDS_PER_UNIT,'seconds_per_stop':STOP_SECONDS,'fixed_seconds_per_order':FIXED_SECONDS,'labour_aed_hour':LABOUR_AED_HOUR,'date_split':metadata['cutoff'],'warehouse_is_simulated':True},'strategies':summary,'comparison':comparisons,'monthly':trend,'algorithm_benchmark':benchmark,'sensitivity':sensitivity,'robustness':robustness,'top_skus':top,'demo_orders':demos,'layout':{'rows':ROWS,'cols':COLS,'walls':sorted(WALLS),'dock':DOCK,'pack':PACK,'faces':FACES},'locations':locs}
        (output/'summary.json').write_text(json.dumps(result,separators=(',',':')))
        write_csv(output/'order_metrics.csv',raw);write_csv(output/'strategies.csv',summary);write_csv(output/'algorithm_benchmark.csv',algorithms);write_csv(output/'sensitivity.csv',sensitivity);write_csv(output/'robustness.csv',robustness)
        con.executescript('DROP TABLE IF EXISTS simulation_results; CREATE TABLE simulation_results(invoice TEXT,date TEXT,slotting TEXT,routing TEXT,order_lines INTEGER,units INTEGER,pick_faces INTEGER,distance_m REAL,estimated_seconds REAL,PRIMARY KEY(invoice,slotting,routing));')
        con.executemany('INSERT INTO simulation_results VALUES (?,?,?,?,?,?,?,?,?)',[tuple(r.values()) for r in raw]);con.commit()
    print(json.dumps({'coverage':result['coverage'],'strategies':summary,'comparison':comparisons,'algorithm_benchmark':benchmark},indent=2),flush=True)
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--db',type=Path,default=ROOT/'data/warehouse.sqlite');p.add_argument('--output',type=Path,default=ROOT/'results');a=p.parse_args();main(a.db,a.output)
