"""Load both UCI Online Retail II worksheets, with auditable filtering."""
import argparse, csv, datetime as dt, hashlib, json, re, sqlite3, tempfile, urllib.request, zipfile
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
URL = 'https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip'
EXPECTED_SHA256 = '572e36277c2390fbfde10664750731e0a86f55e33470d91919085f0408e67bfb'
CUTOFF = '2010-12-01'
SCHEMA = """
PRAGMA foreign_keys=ON;
CREATE TABLE orders(invoice TEXT PRIMARY KEY, ordered_at TEXT NOT NULL);
CREATE TABLE products(sku TEXT PRIMARY KEY, description TEXT NOT NULL);
CREATE TABLE order_lines(invoice TEXT NOT NULL REFERENCES orders(invoice), sku TEXT NOT NULL REFERENCES products(sku), quantity INTEGER NOT NULL CHECK(quantity>0), first_row INTEGER NOT NULL, PRIMARY KEY(invoice,sku)) WITHOUT ROWID;
CREATE TABLE metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL);
CREATE INDEX order_date_idx ON orders(ordered_at);
CREATE INDEX sku_idx ON order_lines(sku);
"""
def download(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists(): return
    print('Downloading UCI archive (~44 MB)...',flush=True)
    with urllib.request.urlopen(URL,timeout=120) as r, path.with_suffix('.part').open('wb') as f:
        while chunk:=r.read(1024*1024): f.write(chunk)
    path.with_suffix('.part').replace(path)

def ingest(archive, db):
    import openpyxl
    download(archive)
    sha=hashlib.file_digest(archive.open('rb'),'sha256').hexdigest()
    if sha!=EXPECTED_SHA256: raise ValueError('Dataset archive checksum differs from the verified release; inspect source before continuing.')
    db.parent.mkdir(parents=True,exist_ok=True)
    tmp=db.with_suffix('.new')
    tmp.unlink(missing_ok=True)
    counts=Counter(); batch=[]; inv={}; products={}
    with tempfile.TemporaryDirectory() as workdir:
        with zipfile.ZipFile(archive) as z:
            name=next(n for n in z.namelist() if n.endswith('.xlsx'))
            source=Path(workdir)/'source.xlsx'
            with z.open(name) as r,source.open('wb') as f:
                while chunk:=r.read(1024*1024): f.write(chunk)
        wb=openpyxl.load_workbook(source,read_only=True,data_only=True)
        with sqlite3.connect(tmp) as con:
            con.executescript(SCHEMA)
            def flush():
                if not batch:return
                con.executemany('INSERT INTO orders VALUES (?,?) ON CONFLICT(invoice) DO UPDATE SET ordered_at=MIN(orders.ordered_at,excluded.ordered_at)',inv.items())
                con.executemany('INSERT OR IGNORE INTO products VALUES (?,?)',products.items())
                con.executemany('INSERT INTO order_lines VALUES (?,?,?,?) ON CONFLICT(invoice,sku) DO UPDATE SET quantity=quantity+excluded.quantity, first_row=MIN(first_row,excluded.first_row)',batch)
                con.commit()
                batch.clear(); inv.clear(); products.clear()
            for sh in wb.worksheets:
                rows=sh.values; header=next(rows)
                if tuple(header[:6])!=('Invoice','StockCode','Description','Quantity','InvoiceDate','Price'): raise ValueError(f'Unexpected schema {header}')
                for row in rows:
                    counts['source_rows']+=1
                    raw_invoice,raw_sku,description,qty,when,price=row[:6]
                    invoice=str(raw_invoice or '').strip()
                    sku=str(raw_sku or '').strip().upper()
                    if not invoice or invoice.upper().startswith('C'):
                        counts['excluded_cancelled_or_missing_invoice']+=1;continue
                    if not isinstance(qty,(int,float)) or qty<=0 or int(qty)!=qty or not isinstance(price,(int,float)) or price<=0:
                        counts['excluded_non_positive_or_invalid_quantity_price']+=1;continue
                    if not re.fullmatch(r'[0-9]{5}[A-Z]{0,3}',sku):
                        counts['excluded_nonstandard_product_code']+=1;continue
                    if not isinstance(when,dt.datetime):
                        counts['excluded_invalid_date']+=1;continue
                    timestamp=when.isoformat(sep=' ',timespec='seconds')
                    inv[invoice]=min(inv.get(invoice,timestamp),timestamp)
                    products[sku]=str(description or 'Unknown').strip()[:160]
                    batch.append((invoice,sku,int(qty),counts['source_rows']))
                    counts['accepted_rows']+=1
                    if len(batch)>=10000:flush()
                print(sh.title,counts['source_rows'],flush=True)
            flush(); wb.close()
            counts['unique_order_sku_pairs']=con.execute('SELECT COUNT(*) FROM order_lines').fetchone()[0]
            counts['unique_orders']=con.execute('SELECT COUNT(*) FROM orders').fetchone()[0]
            counts['unique_products']=con.execute('SELECT COUNT(*) FROM products').fetchone()[0]
            counts['training_orders']=con.execute('SELECT COUNT(*) FROM orders WHERE ordered_at<?',(CUTOFF,)).fetchone()[0]
            counts['holdout_orders']=counts['unique_orders']-counts['training_orders']
            assert counts['source_rows']==sum(v for k,v in counts.items() if k.startswith('excluded_'))+counts['accepted_rows']
            metadata={'source_url':URL,'sha256':sha,'cutoff':CUTOFF,'quality':dict(counts)}
            con.executemany('INSERT INTO metadata VALUES (?,?)',[(k,json.dumps(v)) for k,v in metadata.items()])
        tmp.replace(db)
    print(json.dumps(metadata,indent=2),flush=True)
    return metadata

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--archive',type=Path,default=ROOT/'data/online_retail_ii.zip');parser.add_argument('--db',type=Path,default=ROOT/'data/warehouse.sqlite')
    args=parser.parse_args();ingest(args.archive,args.db)
