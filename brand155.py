"""Browser titles are independent of social sharing metadata."""

LABELS = {
    '/': '체험단 모집·리뷰어 매칭',
    '/external': '외부 체험단 통합검색',
    '/external/recent': '최근 본 체험단',
    '/external/recommended': '추천 체험단',
    '/direct': '직접 모집',
    '/direct/saved': '관심 공고',
    '/campaign/new': '공고 등록',
    '/campaign/start': '무료 공고 작성',
    '/campaign/manage': '내 캠페인 관리',
    '/campaign/templates': '공고 템플릿',
    '/campaign/<int:cid>': '체험단 상세',
    '/campaign/<int:cid>/applicants': '신청자 관리',
    '/campaign/<int:cid>/edit': '공고 수정',
    '/campaign/<int:cid>/stats': '모집 성과',
    '/campaign/<int:cid>/review': '리뷰 등록',
    '/match/<int:cid>': '리뷰어 추천',
    '/reviewers': '리뷰어 매칭',
    '/reviewer/<int:uid>': '리뷰어 프로필',
    '/reviewer/opportunities': '리뷰어 모집 정보',
    '/advertiser': '광고주 센터',
    '/advertiser/<int:uid>': '광고주 프로필',
    '/community': '리뷰어 커뮤니티',
    '/community/new': '커뮤니티 글쓰기',
    '/community/edit/<pid>': '커뮤니티 글 수정',
    '/community/post/<pid>': '커뮤니티 게시글',
    '/community/activity': '커뮤니티 활동',
    '/login': '로그인',
    '/register': '회원가입',
    '/forgot-password': '비밀번호 찾기',
    '/reset-password': '비밀번호 재설정',
    '/dashboard': '내 대시보드',
    '/my/event': '내 가입 혜택',
    '/account': '계정 관리',
    '/profile': '내 프로필',
    '/portfolio': '포트폴리오',
    '/mediakit': '미디어 키트',
    '/performance': '활동 성과',
    '/notifications': '알림센터',
    '/notices': '공지사항',
    '/support': '고객 지원',
    '/guide': '사용 가이드',
    '/plans': '요금제',
    '/billing': '결제 관리',
    '/brands': '브랜드 관리',
    '/ads': '광고센터',
    '/ads/creative': '광고 소재',
    '/ads/preview': '광고 미리보기',
    '/reports': '신고 관리',
    '/terms': '이용약관',
    '/privacy': '개인정보 처리방침',
    '/refund-policy': '환불 정책',
    '/operating-policy': '운영 정책',
    '/collaboration': '협업 센터',
    '/collaboration/alerts': '협업 알림',
    '/collaboration/calendar': '협업 캘린더',
    '/collaboration/compare': '협업 비교',
    '/collaboration/history': '협업 이력',
    '/collaboration/discover': '협업 탐색',
    '/collaboration/items': '협업 항목',
    '/collaboration/jobs': '협업 모집',
    '/collaboration/jobs/<int:jid>': '협업 상세',
    '/collaboration/offers': '협업 제안',
    '/collaboration/offer/<int:target>': '협업 제안하기',
    '/collaboration/applicants/<int:cid>': '협업 신청자',
}


def tab_label(rule, context):
    if rule.startswith('/admin/'):
        return '관리자 센터'
    if rule == '/campaign/<int:cid>' and context.get('r'):
        return context['r']['title']
    if rule == '/direct' and context.get('seo153'):
        title = context['seo153']['title'].removesuffix(' | 체험단 설계소')
        if title != '체험단 직접 모집':
            return title
    return LABELS.get(rule, '')
