#!/usr/bin/env python3
"""Import cumulative wearable-sync ZIPs from the user's incoming folder and publish."""
import csv, datetime as dt, fcntl, hashlib, json, re, sqlite3, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
INCOMING = Path.home() / 'Desktop/ai-market-monitoring/incoming'
FOCUS = {
    'galaxy_buds4_pro':'버즈4 프로','galaxy_buds4':'버즈4','galaxy_buds_on':'버즈 온',
    'galaxy_buds3_fe':'버즈3 FE','galaxy_watch_ultra2_47_lte':'워치 울트라2',
    'galaxy_watch9_40_bt':'워치9','galaxy_watch9_44_bt':'워치9',
    'galaxy_watch8':'워치8','galaxy_watch8_classic':'워치8 클래식',
}
CHANNELS = {'samsung_com':'삼성닷컴','coupang':'비인증점','gmarket':'비인증점','naver':'비인증점',
 '11st':'비인증점','ssg':'비인증점','kakao_tokdeal':'비인증점','kakao_gift':'비인증점',
 'kakao_shopping':'비인증점','emart':'비인증점','himart':'비인증점'}
SHORT = {'쇼마젠시':'쇼마','올인포케이':'올인포','DMAC':'디맥','제이유디지탈':'제이유',
         '포디아이':'포디','엠디텍':'엠디텍','쿠팡':'쿠팡'}

def sha(data): return hashlib.sha256(data).hexdigest()
def run(*args, capture=False, check=True):
    return subprocess.run(args, cwd=ROOT, check=check, text=True, capture_output=capture)

def seller_info(conn, observations):
    names={r[0]:r[1] for r in conn.execute('select seller_key,seller_name from sellers')}
    names.update({r['seller_key']:r.get('seller_name','') for r in observations if r.get('seller_name')})
    products={r[0]:r[1] for r in conn.execute('select product_key,model_name from products')}
    channels={r[0]:r[1] for r in conn.execute('select channel_key,channel_name from channels')}
    aliases=[]
    for official, vals in conn.execute('select seller_name,aliases from official_sellers'):
        aliases.extend((a.strip().lower(),SHORT[official]) for a in (vals or '').split(',') if a.strip())
    return names,products,channels,aliases

def transform(row,names,products,channels,aliases):
    seller=names.get(row.get('seller_key')) or row.get('seller_name','')
    if seller.replace(' ','') in ('삼성디지탈파크','삼성디지털파크'):
        seller='올인포케이'
    channel=row.get('channel_key','')
    if channel=='samsung_com': group='삼성닷컴'
    elif channel=='coupang': group='쿠팡'
    elif '얼리텍' in seller or any(x in (row.get('condition_text') or '') for x in ('해외직구','직구')): group='해외직구'
    else:
        norm=seller.lower().replace(' ','')
        short=next((v for a,v in aliases if a.replace(' ','') in norm),None)
        group='쿠팡' if short=='쿠팡' else ('SOP' if short else '비인증점')
    source='가격비교' if channel in ('gmarket','naver') else '온라인몰'
    details=(row.get('condition_text') or '')+' '+(row.get('raw_note') or '')
    if channel in ('emart','himart','electromart','samsung_store') and any(x in details for x in ('블로그','커뮤니티','카페 게시글')):
        source='오프라인 매장가 근거 확인'
    elif channel in ('emart','himart','electromart','samsung_store'):
        source='온라인몰'
    pickup='무료 픽업' if '픽업' in details and '무료' in details else ('픽업 혜택' if '픽업' in details else '')
    row.update(model=FOCUS.get(row.get('product_key'),products.get(row.get('product_key'),row.get('product_key'))),
               model_name=products.get(row.get('product_key'),row.get('product_key')),
               channel_name=channels.get(channel,channel),seller_name=seller,
               public_channel=group,source_type=source,pickup_benefit=pickup)
    return row

def latest_zip_hashes():
    found=set()
    for p in (ROOT/'manifests').glob('*_sync.json'):
        try: found.add(json.loads(p.read_text()).get('archive_sha256'))
        except Exception: pass
    return found

def import_one(zpath):
    archive_bytes=zpath.read_bytes(); archive_hash=sha(archive_bytes)
    if archive_hash in latest_zip_hashes(): return False
    m=re.search(r'wearable-sync-(\d{4}-\d{2}-\d{2})-(\d{4})\.zip$',zpath.name)
    if not m: return False
    day,hhmm=m.groups(); stamp=f'{day}T{hhmm[:2]}:{hhmm[2:]}:00+09:00'
    with zipfile.ZipFile(zpath) as z:
        names=z.namelist()
        csv_names=[n for n in names if re.fullmatch(r'prices-all-\d{4}-\d{2}-\d{2}-\d{4}\.csv',Path(n).name)]
        obs_names=[n for n in names if Path(n).name.startswith('observations-') and n.endswith('.json')]
        check_names=[n for n in names if Path(n).name.endswith('-undercut-check.md')]
        if len(csv_names)!=1 or len(obs_names)!=1 or len(check_names)!=1: raise ValueError(f'{zpath.name}: CSV/observations/check 파일 구성이 예상과 다릅니다')
        csv_bytes,obs_bytes,check_bytes=(z.read(csv_names[0]),z.read(obs_names[0]),z.read(check_names[0]))
    observations=json.loads(obs_bytes.decode('utf-8-sig'))
    if not isinstance(observations,list) or not observations or any(x.get('observed_at')!=stamp for x in observations):
        raise ValueError(f'{zpath.name}: 관측 시각이 파일명({stamp})과 일치하지 않습니다')
    check_text=check_bytes.decode('utf-8-sig')
    cumulative=re.search(r'누적\s*(\d+)건',check_text)
    with __import__('io').StringIO(csv_bytes.decode('utf-8-sig')) as stream: prices=list(csv.DictReader(stream))
    if not prices or max(r.get('observed_at','') for r in prices)!=stamp: raise ValueError(f'{zpath.name}: CSV 기준 시각이 패키지 시각과 다릅니다')
    if cumulative and int(cumulative.group(1))!=len(prices): raise ValueError(f'{zpath.name}: 점검 기록 누적 건수와 CSV 행 수가 다릅니다')
    if not cumulative: raise ValueError(f'{zpath.name}: 점검 기록에서 누적 건수를 확인하지 못했습니다')
    focus_rows=[r for r in prices if r.get('product_key') in FOCUS]
    if not focus_rows: raise ValueError(f'{zpath.name}: 집중 모델 데이터가 없습니다')
    # Keep all original observations, including repeated fingerprints.
    dst_csv=ROOT/'data/prices'/f'{day}_to_{day}_{hhmm}_cumulative.csv'
    dst_obs=ROOT/'archive/observations'/f'observations-{day}-{hhmm}.json'
    dst_check=ROOT/'archive/checks'/f'{day}-{hhmm}-undercut-check.md'
    dst_csv.write_bytes(csv_bytes);dst_obs.write_bytes(obs_bytes);dst_check.write_bytes(check_bytes)
    conn=sqlite3.connect(ROOT/'data/price_monitoring.sqlite3')
    names,products_map,channel_map,aliases=seller_info(conn,observations)
    enriched=[transform(dict(r),names,products_map,channel_map,aliases) for r in prices]
    combined=json.loads((ROOT/'data/combined.json').read_text())
    coverage=re.search(r'## 미확인 범위\s*\n(.*)',check_text,re.S)
    check_time=re.search(r'확인\s*(\d{1,2}:\d{2})~(\d{1,2}:\d{2})',check_text)
    combined['prices']=enriched
    combined['manifest']={'as_of':stamp,'observations':len(prices),
      'period':[min(r['observed_at'] for r in prices),max(r['observed_at'] for r in prices)],
      'coverage':{'checked':[],'unverified':[coverage.group(1).strip()] if coverage else ['점검 기록에 미확인 범위 미기재']},
      'source':zpath.name,'manifest_included':False}
    (ROOT/'data/combined.json').write_text(json.dumps(combined,ensure_ascii=False)+'\n')
    manifest={'package':zpath.name,'archive_sha256':archive_hash,'manifest_included':False,'as_of':stamp,
      'observation_rows':len(observations),'cumulative_csv_rows':len(prices),'focus_rows':len(focus_rows),
      'survey_window':list(check_time.groups()) if check_time else None,'files':{}}
    for name,data in [(Path(csv_names[0]).name,csv_bytes),(Path(obs_names[0]).name,obs_bytes),(Path(check_names[0]).name,check_bytes)]:
        manifest['files'][name]={'bytes':len(data),'sha256':sha(data)}
    mp=ROOT/'manifests'/f'{day}-{hhmm}_sync.json';mp.write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+'\n')
    conn.close()
    if run('git','diff','--cached','--quiet',capture=True,check=False).returncode!=0: raise ValueError('기존 staged 변경이 있어 자동 커밋을 중단했습니다')
    run('git','add',str(dst_csv.relative_to(ROOT)),str(dst_obs.relative_to(ROOT)),str(dst_check.relative_to(ROOT)),str(mp.relative_to(ROOT)),'data/combined.json','.github/workflows/pages.yml')
    exists=run('git','cat-file','-e',f'HEAD:{dst_csv.relative_to(ROOT)}',capture=True,check=False).returncode==0
    msg=('정정: ' if exists else '')+f'{stamp} 웨어러블 데이터 동기화'
    run('git','commit','-m',msg);run('git','push','origin','main')
    print(f'Published {zpath.name}: {len(prices)} rows, {len(observations)} additions, as_of {stamp}',flush=True)
    return True

def main():
    lock_path=ROOT/'work/sync_incoming.lock';lock_path.parent.mkdir(exist_ok=True)
    with lock_path.open('w') as lock:
        try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError: return
        run('git','fetch','origin',check=False)
        ahead=run('git','rev-list','--count','origin/main..main',capture=True,check=False)
        if ahead.returncode==0 and ahead.stdout.strip() not in ('','0'): run('git','push','origin','main')
        for p in sorted(INCOMING.glob('wearable-sync-*.zip')):
            try: import_one(p)
            except Exception as e: print(f'ERROR {p.name}: {e}',file=sys.stderr,flush=True)
if __name__=='__main__': main()
