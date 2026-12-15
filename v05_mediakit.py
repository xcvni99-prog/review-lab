"""Generate a Korean-language, paginated media kit without network calls."""
import io
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.lib.utils import simpleSplit
from v05_store import categories

def make_pdf(u,p,links,rows,done):
    font='HYSMyeongJo-Medium';pdfmetrics.registerFont(UnicodeCIDFont(font));buf=io.BytesIO();pdf=canvas.Canvas(buf,pagesize=(595,842));pdf.setTitle('Reviewer media kit');y=760
    def header():
        pdf.setFillColorRGB(.92,.87,.96);pdf.rect(0,795,595,47,fill=1,stroke=0);pdf.setFillColorRGB(.16,.14,.23);pdf.setFont(font,16);pdf.drawString(45,811,'REVIEWER MEDIA KIT')
    header()
    lines=[u['name'], 'PREMIUM REVIEWER', '활동 지역: '+(u['region'] or ''),'분야: '+(' · '.join(categories(p['categories'])) if p else u['category'] or ''),p['bio'] if p else '',f'완료 캠페인: {done}건','SNS 채널']+[f"{x['channel']} · {x['followers']}명 (자기 신고) · {x['url']}" for x in links]+['대표 포트폴리오']+[f"{x['title']} · {x['kind']} · {x['url']}" for x in rows]
    for line in lines:
        for part in simpleSplit(str(line),font,11,485) or ['']:
            if y<65:pdf.showPage();header();y=760
            pdf.setFont(font,11);pdf.drawString(55,y,part);y-=19
        y-=5
    pdf.save();buf.seek(0);return buf
