"""Run the local, dependency-free dashboard at http://127.0.0.1:8765."""
import argparse,gzip,json,mimetypes,webbrowser
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from warehouse.routing import route_order
from warehouse.experiments import secs,SPEED_MPS
ROOT=Path(__file__).resolve().parent
SUMMARY=ROOT/'results'/'summary.json'
def load():
    return json.loads(SUMMARY.read_text())
def simulate(data,request):
    orders={o['invoice']:o for o in data['demo_orders']}
    invoice=str(request.get('invoice',''));slotting=request.get('slotting');routing=request.get('routing');algorithm=request.get('algorithm')
    if invoice not in orders or slotting not in ('random','demand') or routing not in ('invoice','nearest') or algorithm not in ('astar','dijkstra'):raise ValueError('Invalid simulation selection')
    o=orders[invoice];locations={s:tuple(p) for s,p in data['locations'][slotting].items()}
    result=route_order(o['skus'],locations,routing,algorithm,request.get('disruption') is True)
    result['estimated_minutes']=round(secs(result['distance_m'],o['units'],len(result['stops']))/60,2) if result['completed'] else None
    result['order']=o
    result['pick_locations']=[{'sku':s,'cell':locations[s]} for s in o['skus']]
    return result
class Handler(BaseHTTPRequestHandler):
    def send_bytes(self,content,mime,status=200):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(content)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(content)
    def json(self,value,status=200):self.send_bytes(json.dumps(value,allow_nan=False).encode(),'application/json; charset=utf-8',status)
    def do_GET(self):
        path=urlsplit(self.path).path
        allowed={'/':ROOT/'static'/'index.html','/app.js':ROOT/'static'/'app.js','/style.css':ROOT/'static'/'style.css','/api/summary':SUMMARY,'/exports/strategies.csv':ROOT/'results'/'strategies.csv','/exports/order_metrics.csv':ROOT/'results'/'order_metrics.csv','/exports/algorithm_benchmark.csv':ROOT/'results'/'algorithm_benchmark.csv','/exports/sensitivity.csv':ROOT/'results'/'sensitivity.csv','/exports/robustness.csv':ROOT/'results'/'robustness.csv'}
        f=allowed.get(path)
        if path=='/exports/order_metrics.csv' and f and not f.is_file() and f.with_suffix('.csv.gz').is_file():
            content=gzip.decompress(f.with_suffix('.csv.gz').read_bytes())
            self.send_response(200);self.send_header('Content-Type','text/csv; charset=utf-8');self.send_header('Content-Disposition','attachment; filename="order_metrics.csv"');self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content);return
        if not f or not f.is_file():self.json({'error':'Not found'},404);return
        mime=mimetypes.guess_type(f.name)[0] or 'application/octet-stream'
        if path.startswith('/exports/'):
            content=f.read_bytes();self.send_response(200);self.send_header('Content-Type','text/csv; charset=utf-8');self.send_header('Content-Disposition',f'attachment; filename="{f.name}"');self.send_header('Content-Length',str(len(content)));self.end_headers();self.wfile.write(content)
        else:self.send_bytes(f.read_bytes(),mime+'; charset=utf-8')
    def do_POST(self):
        if urlsplit(self.path).path!='/api/simulate':self.json({'error':'Not found'},404);return
        try:
            n=int(self.headers.get('Content-Length','0'))
            if not 0<n<=10000:raise ValueError('Invalid request size')
            request=json.loads(self.rfile.read(n))
            if not isinstance(request,dict):raise ValueError('Invalid request')
            self.json(simulate(self.server.summary,request))
        except (ValueError,TypeError,KeyError) as exc:self.json({'error':str(exc)},400)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8765);parser.add_argument('--open',action='store_true');args=parser.parse_args()
    if not SUMMARY.exists():raise SystemExit('Run python -m warehouse.experiments first.')
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);server.summary=load();url=f'http://127.0.0.1:{args.port}'
    print(f'Fulfilment IQ is available at {url}. Press Ctrl+C to stop.',flush=True)
    if args.open:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
