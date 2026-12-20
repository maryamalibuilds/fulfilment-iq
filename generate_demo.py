"""Export the self-contained browser portfolio demo from the tested Python app.

The hosted version replays a finite set of 320 Python-calculated route
scenarios (20 example invoices × 16 combinations). It does not run a
Python server or recalculate routes in the browser.
"""
from pathlib import Path
from itertools import product
import json
import shutil
from run import load, simulate

ROOT = Path(__file__).resolve().parent
OUT = ROOT / 'docs'
ROUTES = OUT / 'demo' / 'routes'
GITHUB_RESULTS = 'https://github.com/maryamalibuilds/fulfilment-iq/raw/refs/heads/main/results/'

def export():
    ROUTES.mkdir(parents=True, exist_ok=True)
    data = load()
    (OUT/'demo'/'summary.json').write_text(json.dumps(data, separators=(',', ':'), allow_nan=False))
    shutil.copyfile(ROOT/'static'/'style.css', OUT/'demo'/'style.css')

    html = (ROOT/'static'/'index.html').read_text()
    html = html.replace('href="/style.css"', 'href="demo/style.css"').replace('src="/app.js"', 'src="demo/app.js"')
    for name in ['strategies.csv', 'sensitivity.csv', 'robustness.csv']:
        html = html.replace(f'href="/exports/{name}"', f'href="{GITHUB_RESULTS}{name}"')
    html = html.replace('href="/exports/order_metrics.csv"', f'href="{GITHUB_RESULTS}order_metrics.csv.gz"').replace('Order-level data ↓','Order-level CSV (.gz) ↓')
    html = html.replace('Portfolio research prototype<br>Single-picker simulation', 'Browser portfolio demo<br>Precomputed route scenarios')
    html = html.replace('Select an actual held-out order. Pick locations are modelled.', 'Select a historical holdout order. This browser demo replays routes calculated by the Python simulator; pick locations are modelled.')
    html = html.replace('Planning time', 'Recorded planning time')
    html = html.replace('<div id="error" hidden role="alert"></div>', '<div class="portfolio-note">Interactive browser preview · Historical demand, simulated warehouse · <a href="https://github.com/maryamalibuilds/fulfilment-iq">Source code &amp; full Python model ↗</a></div><div id="error" hidden role="alert"></div>')
    (OUT/'index.html').write_text(html)

    css = OUT/'demo'/'style.css'
    css.write_text(css.read_text() + '\n.portfolio-note{font-size:12px;color:#526875;margin:0 0 18px;padding:10px 13px;background:#fff;border:1px solid #dfe8ea;border-radius:8px;line-height:1.5}.portfolio-note a{color:#087c72;font-weight:600}\n')

    js = (ROOT/'static'/'app.js').read_text()
    original = "const res=await fetch('/api/simulate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({invoice:$('invoice').value,slotting:$('slotting').value,routing:$('routing').value,algorithm:$('algorithm').value,disruption:$('disruption').checked})});const result=await res.json();if(!res.ok)throw Error(result.error);"
    replacement = """const key=[$('slotting').value,$('routing').value,$('algorithm').value,String($('disruption').checked)].join('-');const invoice=$('invoice').value;const res=await fetch('demo/routes/'+encodeURIComponent(invoice)+'.json');if(!res.ok)throw Error('Route example unavailable');const routes=await res.json();const result=routes[key];if(!result)throw Error('Route scenario unavailable');"""
    if original not in js:
        raise RuntimeError('Simulator request changed; revise static preview adapter.')
    js=js.replace(original,replacement).replace("fetch('/api/summary')", "fetch('demo/summary.json')").replace("'Planning…'","'Loading route…'").replace("'Planning time'","'Recorded planning time'").replace("'Measured computation'","'Python benchmark run'").replace("'Simulated path so far'","'Complete modelled route'")
    (OUT/'demo'/'app.js').write_text(js)
    # .nojekyll makes the generated static output pass through unchanged.
    (OUT/'.nojekyll').write_text('')
    count=0
    for order in data['demo_orders']:
        runs={}
        for slotting,routing,algorithm,disruption in product(('random','demand'),('invoice','nearest'),('astar','dijkstra'),(False,True)):
            req=dict(invoice=order['invoice'],slotting=slotting,routing=routing,algorithm=algorithm,disruption=disruption)
            key='-'.join((slotting,routing,algorithm,str(disruption).lower()))
            runs[key]=simulate(data,req)
            count+=1
        (ROUTES/f"{order['invoice']}.json").write_text(json.dumps(runs,separators=(',', ':'),allow_nan=False))
    print(f'Exported {count} route scenarios.')

if __name__ == '__main__':
    export()
