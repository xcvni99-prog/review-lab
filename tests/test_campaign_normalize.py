import datetime as dt
import pytest
from campaign_normalize import relative_deadline, recruitment_counts, reward_points, campaign_kind

@pytest.mark.parametrize('text,expected', [('17 일 남음','2026-12-31'), ('D - 3','2026-12-17'), ('오늘마감','2026-12-14'), ('D-Day','2026-12-14'), ('오늘 선정 마감',None), ('리뷰 마감',None)])
def test_dates(text,expected):
    assert relative_deadline(text,dt.date(2026,12,14)) == expected

@pytest.mark.parametrize('text,expected', [('신청 9102 / 1',(9102,1)), ('신청 49명 / 모집 5명',(49,5)), ('신청 801 / 모집 5',(801,5)), ('신청 0 / 3명',(0,3)), ('신청 1 / 0',(1,None))])
def test_counts(text,expected):
    assert recruitment_counts(text) == expected

def test_reward():
    assert reward_points('500,000 P') == 500000
    assert reward_points('10만원 상당') is None
    assert campaign_kind('선착순 구매형') == '구매형'
    assert campaign_kind('페이백') == '페이백'
