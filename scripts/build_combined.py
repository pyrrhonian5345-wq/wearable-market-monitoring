#!/usr/bin/env python3
"""Build the dashboard data bundle from the current cumulative price CSV."""
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRICE_FILE = ROOT / 'data/prices.csv'
COMBINED_FILE = ROOT / 'data/combined.json'
MODEL_FILE = ROOT / 'masters/model_master.csv'
SELLER_FILE = ROOT / 'masters/seller_master.csv'
AD_FILE = ROOT / 'data/ad_exposure.csv'
RANK_LATEST_FILE = ROOT / 'data/rankings/latest.json'
RANK_HISTORY_FILE = ROOT / 'data/rankings/history.json'

DISPLAY_ORDER = [
    'galaxy_buds4_pro', 'galaxy_buds4', 'galaxy_buds_on', 'galaxy_buds3_fe',
    'galaxy_watch_ultra2_47_lte', 'galaxy_watch9_44_bt', 'galaxy_watch9_44_lte',
    'galaxy_watch9_40_bt', 'galaxy_watch9_40_lte', 'galaxy_watch8_classic_46_bt',
    'galaxy_watch8_classic_46_lte', 'galaxy_watch8_44_bt', 'galaxy_watch8_44_lte',
    'galaxy_watch8_40_bt', 'galaxy_watch8_40_lte',
]
KEY_ALIASES = {
    'galaxy_watch_ultra2': 'galaxy_watch_ultra2_47_lte',
    'galaxy_watch8': 'galaxy_watch8_40_bt',
    'galaxy_watch8_classic': 'galaxy_watch8_classic_46_bt',
}
KEY_TO_SELLER = {
    'samsung_com': '삼성닷컴', 'samsung_com_official': '삼성닷컴', 'coupang': '쿠팡',
    'coupang_listing_': '쿠팡', 'gmarket_upisystem_': '유피시스템',
    'naver_upsystem_': '유피시스템', 'gmarket_samsungstoreyk_': '삼성스토어YK',
    'kakao_samsungstoreyk_': '삼성스토어YK', 'gmarket_beritek_': '베리텍정보통신',
    'gmarket_sellerhubshop_': '셀러허브샵', 'gmarket_judigital_': '제이유디지탈',
    'gmarket_jeiyu': '제이유디지탈', '11st_mdtech_': '엠디텍', 'emart_mdtek_': '엠디텍',
    '11st_podiai_': '포디아이', 'naver_fodi_': '포디아이', 'naver_mdtech_': '엠디텍',
    'naver_shomagency_': '쇼마젠시', 'kakao_dmacshop_': 'DMAC',
    'gmarket_allinfok_': '올인포케이', 'naver_allinfok_': '올인포케이',
    'gmarket_samsungdigitalpark_': '올인포케이', 'gmarket_twoplus': 'two-plus',
    'gmarket_hongkongphone_': 'HKPHONE', 'naver_hkphone_': 'HKPHONE',
    'gmarket_official_watch9': 'G마켓 공식 상품', 'gmarket_official_': 'G마켓 공식 상품',
    '11st_official_': '11번가 공식 상품', 'gmarket_shinsegaemall_': '신세계몰',
    'ssg_samsungyk_': '(주)삼성전자YK', 'gmarket_ritemz_': '리템즈',
    'naver_gaegaetong_': '가개통 매물', 'kakao_tshopping_': '오늘의쇼핑',
    'kakao_hgmarket_': '호갱마켓', 'kakao_gift_samsung_': '삼성전자',
    'kakao_gift_search_': '카카오 선물하기(검색 표시)',
    'naver_official_buds4pro': '[공식] 삼성전자 갤럭시 버즈4 프로',
    'himart_': '하이마트',
}
CHANNEL_NAMES = {
    'samsung_com': '삼성닷컴', 'coupang': '쿠팡', 'gmarket': 'G마켓', 'naver': '네이버',
    '11st': '11번가', 'kakao_tokdeal': '카카오톡딜', 'kakao_gift': '카카오선물하기',
    'ssg': 'SSG', 'emart': '이마트', 'himart': '하이마트', 'auction': '옥션', 'lotteon': '롯데ON',
}
BUDS_SOP = {'제이유디지탈', '포디아이', '엠디텍'}
WATCH_SOP = {'쇼마젠시', 'DMAC', '올인포케이'}


def read_csv(path):
    with path.open(encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def short_name(name):
    value = name.removeprefix('갤럭시 ')
    value = value.replace('블루투스', 'BT')
    return value


def seller_for(key):
    key = key or ''
    for prefix, name in sorted(KEY_TO_SELLER.items(), key=lambda item: len(item[0]), reverse=True):
        if key.startswith(prefix):
            return name
    return '판매자 미상' if not key else key


def channel_group(row, seller):
    ck = row.get('channel_key', '')
    product = row.get('product_key', '')
    family = 'buds' if product.startswith('galaxy_buds') else ('watch' if product.startswith('galaxy_watch') else '')
    if ck == 'coupang' or seller == '쿠팡':
        return '쿠팡'
    if ck == 'samsung_com' or seller == '삼성닷컴':
        return '삼성닷컴'
    if seller in ('얼리텍', 'two-plus', 'HKPHONE') or '해외직구' in row.get('condition_text', '') or '직구' in row.get('condition_text', ''):
        return '해외직구'
    if family == 'buds' and seller in BUDS_SOP:
        return 'SOP'
    if family == 'watch' and seller in WATCH_SOP:
        return 'SOP'
    return '비인증점'


def source_type(channel_key, row):
    evidence = (row.get('condition_text', '') + ' ' + row.get('raw_note', '')).lower()
    if channel_key in ('gmarket', 'naver'):
        return '가격비교'
    if channel_key in ('emart', 'himart') and any(x in evidence for x in ('블로그', '커뮤니티', '카페 게시글')):
        return '오프라인 매장가 근거 확인'
    return '온라인몰'


def rank_snapshot(rows):
    if not rows:
        return None
    dates = sorted({r.get('observed_at', '')[:10] for r in rows if r.get('observed_at')})
    if not dates:
        return None
    day = dates[-1]
    on_day = [r for r in rows if r.get('observed_at', '').startswith(day)]
    groups = {}
    buds_sop = {'엠디텍', '제이유디지탈', '포디아이'}
    watch_sop = {'쇼마젠시', 'DMAC', '올인포케이'}
    for r in on_day:
        key = r.get('model', '')
        item = groups.setdefault(key, {'product_key': '', 'model': key, 'sop_ads': [], 'competitor_ads': []})
        rank = int(r.get('ad_rank') or 99)
        seller = r.get('seller', '')
        kind = 'overseas' if any(x in seller for x in ('크로켓', '얼리텍', 'HKPHONE')) else ('coupang' if '쿠팡' in seller else 'seller')
        family_sop = watch_sop if '워치' in key else buds_sop
        if kind == 'seller' and seller in family_sop:
            item['sop_ad_status'] = 'present'
            item['sop_ads'].append({'seller': seller, 'rank_start': rank, 'rank_end': rank,
                                    'price': int(r['price']) if r.get('price', '').isdigit() else None})
        else:
            item.setdefault('non_sop_ads', []).append(seller)
            if kind == 'overseas' or kind == 'coupang':
                item['competitor_ads'].append(seller + (' · 해외직구' if kind == 'overseas' else ''))
    for item in groups.values():
        if not item['sop_ads']:
            item['sop_ad_status'] = 'confirmed_absent'
        if item.get('non_sop_ads'):
            item['competitor_ads'] = sorted(set(item['competitor_ads'] + item['non_sop_ads']))
            del item['non_sop_ads']
        item['sop_ad_status'] = item.get('sop_ad_status', 'confirmed_absent')
    for item in groups.values():
        item['product_key'] = next((k for k, v in {
            'galaxy_buds4_pro': '버즈4 프로', 'galaxy_buds4': '버즈4', 'galaxy_buds_on': '버즈 온',
            'galaxy_buds3_fe': '버즈3 FE', 'galaxy_watch_ultra2_47_lte': '워치 울트라2',
            'galaxy_watch9': '워치9', 'galaxy_watch8': '워치8',
            'galaxy_watch8_classic': '워치8 클래식'}.items() if v == item['model']), '')
        item['sop_ads'] = list({(x['seller'], x['rank_start'], x['rank_end']): x for x in item['sop_ads']}.values())
        item['sop_ads'].sort(key=lambda x: (x['rank_start'], x['seller']))
        item['competitor_ads'] = sorted(set(item['competitor_ads']))
        item['organic_rank'] = None
        item['competitor_position_note'] = ''
    latest_time = max(str(r.get('observed_at', '')) for r in on_day).replace(' ', 'T')
    return {'observed_at': latest_time + ':00+09:00',
            'source_note': 'data/ad_exposure.csv', 'catalog_seller_list_includes_ads': False,
            'models': list(groups.values())}


def build_rankings():
    ad_rows = read_csv(AD_FILE) if AD_FILE.exists() else []
    snapshot = rank_snapshot(ad_rows)
    if not snapshot:
        return
    history = json.loads(RANK_HISTORY_FILE.read_text(encoding='utf-8')) if RANK_HISTORY_FILE.exists() else []
    by_day = {str(x.get('observed_at', ''))[:10]: x for x in history if x.get('observed_at')}
    by_day[snapshot['observed_at'][:10]] = snapshot
    history = [by_day[k] for k in sorted(by_day)]
    RANK_HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    RANK_LATEST_FILE.write_text(json.dumps(snapshot, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    build_rankings()
    models_raw = read_csv(MODEL_FILE)
    by_model_key = {r.get('model_key', ''): r for r in models_raw}
    models = []
    for order, key in enumerate(DISPLAY_ORDER, 1):
        source_key = key
        if key == 'galaxy_watch_ultra2_47_lte': source_key = 'galaxy_watch_ultra2'
        elif key == 'galaxy_watch8_40_bt': source_key = 'galaxy_watch8'
        elif key == 'galaxy_watch8_classic_46_bt': source_key = 'galaxy_watch8_classic'
        m = by_model_key.get(source_key)
        if not m:
            continue
        full = m['model_name']
        variant = ''
        if key.endswith('_40_bt'): variant = '40mm BT'
        elif key.endswith('_40_lte'): variant = '40mm LTE'
        elif key.endswith('_44_bt'): variant = '44mm BT'
        elif key.endswith('_44_lte'): variant = '44mm LTE'
        elif key.endswith('_46_bt'): variant = '46mm BT'
        elif key.endswith('_46_lte'): variant = '46mm LTE'
        elif key == 'galaxy_watch_ultra2_47_lte': variant = '47mm LTE'
        if variant and variant not in full:
            full = f"{full} {variant.replace(' BT',' 블루투스')}"
        models.append({'product_key': key, 'model_name': full, 'short_name': short_name(full),
                       'variant': variant, 'is_focus': '1', 'active': '1', 'display_order': str(order)})
    model_by_key = {m['product_key']: m for m in models}
    sellers = read_csv(SELLER_FILE)
    seller_types = {r.get('seller_name', ''): r.get('seller_type', '') for r in sellers}
    raw = read_csv(PRICE_FILE)
    ad_exposure = read_csv(AD_FILE) if AD_FILE.exists() else []
    prices = []
    for r in raw:
        key = KEY_ALIASES.get(r.get('product_key', ''), r.get('product_key', ''))
        if key not in model_by_key:
            continue
        seller = seller_for(r.get('seller_key', ''))
        channel = channel_group({**r, 'product_key': key}, seller)
        model = model_by_key.get(key)
        fallback = key.replace('_', ' ')
        prices.append({
            'model': model['short_name'] if model else fallback,
            'product_key': key,
            'model_name': model['model_name'] if model else fallback,
            'channel': channel,
            'channel_key': r.get('channel_key', ''),
            'channel_name': CHANNEL_NAMES.get(r.get('channel_key', ''), r.get('channel_key', '')),
            'source_type': source_type(r.get('channel_key', ''), r),
            'pickup_benefit': '무료 픽업' if ('픽업' in r.get('condition_text', '') and '무료' in r.get('condition_text', '')) else ('픽업 혜택' if '픽업' in r.get('condition_text', '') else ''),
            'seller': seller, 'seller_name': seller, 'seller_type': seller_types.get(seller, ''),
            'seller_key': r.get('seller_key', ''), 'observed_at': r.get('observed_at', ''),
            'comparable_price': r.get('comparable_price', ''), 'url': r.get('url', ''),
            'verification_status': r.get('verification_status', ''),
            'is_excluded': r.get('is_excluded', '0'), 'stock_status': r.get('stock_status', ''),
            'business_info': r.get('business_info', ''), 'return_shipping_fee': r.get('return_shipping_fee', ''),
            'product_condition': r.get('product_condition', ''), 'import_route': r.get('import_route', ''),
            'catalog_rank': r.get('catalog_rank', ''), 'verification_level': r.get('verification_level', ''),
            'option_details': r.get('option_details', ''), 'condition_text': r.get('condition_text', ''),
        })
    previous = json.loads(COMBINED_FILE.read_text(encoding='utf-8')) if COMBINED_FILE.exists() else {}
    as_of = max((r.get('observed_at', '') for r in raw), default='')
    manifest = {'as_of': as_of, 'source_file': 'data/prices.csv', 'row_count': len(raw),
                'coverage': {'checked': [], 'unverified': ['이번 CSV에는 조사 범위 manifest가 없어 포함된 관측 행만 반영했습니다.']}}
    combined = {'prices': prices, 'events': previous.get('events', []), 'manifest': manifest,
                'models': models, 'ad_exposure': ad_exposure}
    COMBINED_FILE.write_text(json.dumps(combined, ensure_ascii=False, separators=(',', ':')) + '\n', encoding='utf-8')
    print(f"built {COMBINED_FILE}: {len(prices)} price rows, {len(models)} dashboard models, as_of {as_of}")


if __name__ == '__main__':
    main()
