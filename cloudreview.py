"""Cloudreview public detail adapter, based on recorded public campaign headers."""
import re


def campaign_fields(text, label):
    # The list anchor is the offer, not necessarily the campaign title.
    # Match the same offer inside the detail header, before the recruitment table.
    clean = lambda s: ' '.join(s.split())
    offer = clean(label)
    if not offer or len(offer) > 180:
        return {}
    header = clean(text).split('캠페인 타입', 1)[0]
    if '모집 기간' not in text or '캠페인 타입' not in text:
        return {}
    pattern = r'\[([^\]]{1,25})\]\s+(.{2,180}?)\s+' + re.escape(offer) + r'\s+제공\s*([^\[]*?)(?=\s*(?:\[[^\]]+\]|Layer\s+\d+|$))'
    match = re.search(pattern, header)
    if not match:
        return {}
    category, title, value = (clean(v) for v in match.groups())
    if title in ('클라우드리뷰', '캠페인 정보') or re.search(r'로그인|회원가입|캠페인 타입|제공', title):
        return {}
    amount = re.search(r'([\d,]+)\s*원\s*상당', value)
    points = re.search(r'\+?([\d,]+)\s*P\b', value, re.I)
    benefit = offer + (f' · {amount[1]}원 상당' if amount else '')
    if points:
        benefit += f' · {int(points[1].replace(",", "")):,} 포인트'
    kind_match = re.search(r'캠페인 타입\s*(배송형|방문형|기자단|구매형|구매평|페이백)', text)
    kind = kind_match[1] if kind_match else ''
    # A cash-looking offer accompanied by a platform point value must not be
    # recorded as a separately verified cash fee.
    fee_match = re.search(r'원고료\s*[:：]?\s*([\d,]+)\s*원', offer)
    fee = int(fee_match[1].replace(',', '')) if fee_match and not points else None
    return dict(title=title, benefit=benefit, fee=fee, kind=kind, category=category)
