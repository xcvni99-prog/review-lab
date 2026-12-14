"""Recruitment text normalization; points are not cash fees."""
import datetime as dt
import re


def relative_deadline(text, today):
    if re.search(r'오늘\s*선정\s*마감|선정\s*D\s*-', text):
        return None
    m = re.search(r'(\d{1,3})\s*일\s*남음|\bD\s*-\s*(\d{1,3})\b', text, re.I)
    if m:
        days = int(m.group(1) or m.group(2))
        return (today + dt.timedelta(days=days)).isoformat() if days <= 180 else None
    if re.search(r'오늘\s*(?:모집\s*)?마감|오늘까지|\bD\s*-\s*day\b', text, re.I):
        return today.isoformat()
    return None


def recruitment_counts(text):
    m = re.search(r'신청\s*([\d,]+)\s*명?\s*/\s*(?:모집\s*)?([\d,]+)\s*명?', text)
    if not m:
        return None, None
    applicants, capacity = (int(x.replace(',', '')) for x in m.groups())
    return applicants, capacity if capacity > 0 else None


def reward_points(text):
    m = re.search(r'(?<![\d,])([\d,]+)\s*(?:P\b|포인트)|\bP\s*([\d,]+)', text, re.I)
    return int((m[1] or m[2]).replace(',', '')) if m else None


def campaign_kind(text):
    for kind, pattern in [('페이백', '페이백'), ('구매형', '구매형'), ('구매평', '구매평'), ('기자단', '기자단'), ('배송형', '배송형|배송체험'), ('방문형', '방문형')]:
        if re.search(pattern, text):
            return kind
    return ''
