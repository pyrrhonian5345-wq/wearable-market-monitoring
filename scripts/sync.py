#!/usr/bin/env python3
"""Validate and accumulate dated wearable market packages."""
import argparse, csv, datetime as dt, hashlib, json, shutil, time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATE_FORMAT='%Y-%m-%d'
FILES={'prices':'data/prices','latest':'data/latest','events':'data/events','report':'reports'}
OPTIONAL_OBSERVATION_FIELDS=('business_info','stock_status','return_shipping_fee','product_condition','import_route','catalog_rank','verification_level','option_details')

def read_master(name):
    with (ROOT/'masters'/f'{name}_master.csv').open(encoding='utf-8-sig',newline='') as f: return list(csv.DictReader(f))

def apply_masters(rows):
    models={r['product_key']:r for r in read_master('model') if r.get('product_key')}
    sellers={r['seller_key']:r for r in read_master('seller') if r.get('seller_key')}
    channels={r['channel_key']:r for r in read_master('channel') if r.get('channel_key')}
    enriched=[]
    for source in rows:
        row=dict(source); model=models.get(row.get('product_key',''),{}); seller=sellers.get(row.get('seller_key',''),{}); channel=channels.get(row.get('channel_key',''),{})
        if model:
            row['model']=model.get('short_name') or model.get('model_name','')
            row['model_name']=model.get('model_name','')
        if seller: row['seller_name']=seller.get('seller_name') or row.get('seller_name','')
        if channel: row['channel_name']=channel.get('channel_name','')
        group=seller.get('public_group','')
        if group not in ('SOP','쿠팡','해외직구','비인증점','삼성닷컴'): group=channel.get('public_group','비인증점')
        row['public_channel']=group or '비인증점'
        for key in OPTIONAL_OBSERVATION_FIELDS: row.setdefault(key,'')
        enriched.append(row)
    return enriched

def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024*1024),b''): h.update(chunk)
    return h.hexdigest()

def check_manifest(manifest, paths):
    if not isinstance(manifest,dict): return
    hashes=manifest.get('hashes',manifest.get('파일 해시',manifest.get('files',{})))
    if isinstance(hashes,dict):
        for p in paths:
            info=hashes.get(p.name,{})
            expected=info.get('sha256') if isinstance(info,dict) else info
            if expected and str(expected).lower()!=digest(p): raise ValueError(f'{p.name}: manifest 해시 불일치')
    counts=manifest.get('row_counts',manifest.get('행 수',manifest.get('counts',{})))
    if isinstance(counts,dict):
        for p in paths:
            if p.name.endswith('_prices.csv'):
                expected=counts.get(p.name,counts.get('prices',counts.get('prices_rows')))
                if expected is not None:
                    with p.open(encoding='utf-8-sig',newline='') as f: actual=max(0,sum(1 for _ in csv.reader(f))-1)
                    if int(expected)!=actual: raise ValueError(f'{p.name}: 행 수 불일치 ({actual}/{expected})')

def normalize_date(p):
    stem=p.name.split('_',1)[0]
    try: return dt.datetime.strptime(stem,DATE_FORMAT).date()
    except ValueError: raise ValueError(f'날짜 형식은 YYYY-MM-DD여야 합니다: {p.name}')

def load_bundle(paths):
    bundles={}
    for p in paths:
        if not p.is_file(): raise ValueError(f'파일이 없습니다: {p}')
        date=normalize_date(p); parts=p.name.split('_',1)
        if len(parts)!=2: raise ValueError(f'파일명 형식 오류: {p.name}')
        key=parts[1].rsplit('.',1)[0]
        if key in ('daily','weekly'): key='report'
        if key not in FILES and key!='manifest': raise ValueError(f'지원하지 않는 패키지 파일: {p.name}')
        bundles.setdefault(date,{})[key]=p
    return bundles

def process(date, bundle):
    required={'prices','latest','events','manifest'}
    absent=required-set(bundle)
    if absent: raise ValueError(f'{date}: 필수 구성 누락: {", ".join(sorted(absent))}')
    manifest_path=bundle['manifest']; manifest=json.loads(manifest_path.read_text(encoding='utf-8-sig'))
    check_manifest(manifest,[p for k,p in bundle.items() if k!='manifest'])
    price_path=bundle['prices']
    with price_path.open(encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if not reader.fieldnames: raise ValueError(f'{price_path.name}: CSV 헤더가 없습니다')
        incoming=list(reader); fields=reader.fieldnames
    if len(fields)!=len(set(fields)): raise ValueError(f'{price_path.name}: 중복 헤더가 있습니다')
    # Age out rows to archive, preserving the original headers.
    cutoff=date-dt.timedelta(days=365*2)
    for old in sorted((ROOT/'data/prices').glob('*_prices.csv')):
        olddate=normalize_date(old)
        if olddate<cutoff:
            target=ROOT/'archive'/old.name; target.parent.mkdir(parents=True,exist_ok=True); shutil.move(str(old),str(target))
    target=ROOT/'data/prices'/price_path.name
    prior=[]
    if target.exists():
        with target.open(encoding='utf-8-sig',newline='') as f: prior=list(csv.DictReader(f))
    combined=[]; seen=set()
    for row in prior+incoming:
        fp=row.get('fingerprint') or row.get('Fingerprint')
        if not fp:
            fp=hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        if fp not in seen: seen.add(fp); combined.append(row)
    with target.open('w',encoding='utf-8-sig',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore'); writer.writeheader(); writer.writerows(combined)
    for key in ('latest','events'):
        src=bundle[key]; payload=json.loads(src.read_text(encoding='utf-8-sig'))
        out=ROOT/FILES[key]/src.name; out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(payload,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    if 'report' in bundle:
        src=bundle['report']; dest=ROOT/'reports'/'daily'/src.name; dest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,dest)
    mdest=ROOT/'manifests'/manifest_path.name; mdest.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(manifest_path,mdest)
    # Rebuild dashboard input from all dated files, deduplicating by fingerprint.
    all_rows=[]; seen=set()
    for p in sorted((ROOT/'data/prices').glob('*_prices.csv')):
        with p.open(encoding='utf-8-sig',newline='') as f:
            for row in csv.DictReader(f):
                fp=row.get('fingerprint') or hashlib.sha256(json.dumps(row,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
                if fp not in seen: seen.add(fp); all_rows.append(row)
    events=[]
    for p in sorted((ROOT/'data/events').glob('*_events.json')):
        payload=json.loads(p.read_text(encoding='utf-8'))
        events.extend(payload if isinstance(payload,list) else payload.get('events',payload.get('이벤트',[])))
    all_rows=apply_masters(all_rows)
    combined_data={'prices':all_rows,'events':events,'manifest':manifest}
    (ROOT/'data/combined.json').write_text(json.dumps(combined_data,ensure_ascii=False)+'\n',encoding='utf-8')
    print(f'{date}: {len(incoming)}행 입력, {len(combined)}행 날짜 파일, {len(all_rows)}행 대시보드 데이터')

def main():
    ap=argparse.ArgumentParser(); ap.add_argument('files',nargs='*',type=Path); ap.add_argument('--watch',type=Path); ap.add_argument('--interval',type=int,default=30); args=ap.parse_args()
    if args.watch:
        seen=set()
        while True:
            candidates=sorted(p for p in args.watch.glob('*') if p.is_file())
            fresh=[p for p in candidates if str(p.resolve()) not in seen]
            if fresh:
                try:
                    bundles=load_bundle(fresh)
                    for date,bundle in bundles.items(): process(date,bundle)
                    seen.update(str(p.resolve()) for p in fresh)
                except Exception as e: print(f'대기 중: {e}',flush=True)
            time.sleep(max(5,args.interval))
    else:
        if not args.files: ap.error('패키지 파일 경로를 입력하거나 --watch 디렉터리를 지정하세요')
        bundles=load_bundle(args.files)
        for date,bundle in bundles.items(): process(date,bundle)
if __name__=='__main__': main()
