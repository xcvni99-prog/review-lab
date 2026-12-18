"""Read-only advertising preview; no reservations, payment or metric writes."""
from datetime import date,timedelta
import v05_policy as policy
import v05_store as store

def preview(c,u,category,starts,days):
    role=u['role'];plan=u['plan']
    if role not in policy.AD_PRICES or plan not in policy.PLANS or category not in policy.CATEGORIES or days not in policy.AD_PRICES[role]:raise ValueError('광고 조건을 확인하세요.')
    try:
        start=date.fromisoformat(starts);end=start+timedelta(days=days)
    except (ValueError,OverflowError,TypeError):raise ValueError('광고 시작일을 확인하세요.') from None
    if starts<store.today():raise ValueError('지난 날짜는 신청할 수 없습니다.')
    price=policy.ad_price(role,days,plan);base=policy.AD_PRICES[role][days]
    return dict(name=u['name'],role=role,plan=plan,category=category,starts=start.isoformat(),ends=end.isoformat(),last=(end-timedelta(days=1)).isoformat(),days=days,price=price,base=base,saving=base-price,available=store.available(c,role,category,start.isoformat(),end.isoformat()),slots=store.ad_cap(c,role,category),public=bool(u['public']),locations=['리뷰어 찾기 · 분야별 홍보 리뷰어 및 광고주 안내 페이지'] if role=='reviewer' else ['홈 · 분야별 추천 광고주','홈 기본 회전 · 관련 공개 모집 페이지','광고주 센터 · 분야별 홍보 광고주'])
