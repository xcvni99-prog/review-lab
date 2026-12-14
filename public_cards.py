"""Conservative extraction from public campaign cards, without detail-page login."""
from html.parser import HTMLParser
import re
from urllib.parse import urlsplit
from campaign_normalize import relative_deadline, recruitment_counts

VOID = set('area base br col embed hr img input link meta param source track wbr'.split())

class Node:
    def __init__(self, tag='', attrs=None, parent=None):
        self.tag, self.attrs, self.parent = tag, attrs or {}, parent
        self.children = []
    def nodes(self):
        yield self
        for child in self.children:
            if isinstance(child, Node):
                yield from child.nodes()
    def parts(self):
        if self.tag in ('script','style','template','noscript'): return []
        result = []
        for child in self.children:
            result.extend(child.parts() if isinstance(child, Node) else [child])
        return result

class CardTree(HTMLParser):
    def __init__(self):
        super().__init__(); self.root = Node(); self.current = self.root
    def handle_starttag(self, tag, attrs):
        node = Node(tag,dict(attrs),self.current); self.current.children.append(node)
        if tag not in VOID: self.current = node
    def handle_startendtag(self,tag,attrs):
        self.handle_starttag(tag,attrs)
        if tag not in VOID: self.handle_endtag(tag)
    def handle_endtag(self, tag):
        node = self.current
        while node.parent is not None:
            if node.tag == tag:
                self.current = node.parent; return
            node = node.parent
    def handle_data(self,data):
        if data.strip(): self.current.children.append(' '.join(data.split()))

DATE = re.compile(r'\d{1,3}\s*일\s*남음|\bD\s*-\s*(?:day|\d{1,3})\b|오늘\s*(?:모집\s*)?마감|오늘까지',re.I)
COUNT = re.compile(r'(?:신청|선착순)\s*[\d,]+\s*명?\s*/\s*(?:모집\s*)?[\d,]+\s*명?')
CLOSED = re.compile(r'모집\s*종료|신청\s*종료|모집\s*완료|선정\s*완료|마감\s*완료')

def extract_cards(html, name, base, canonical, detail, today):
    if name not in ('리뷰노트','미블'): return {}
    tree = CardTree(); tree.feed(html)
    host = urlsplit(base).hostname
    def link_for(n):
        if n.tag != 'a' or not n.attrs.get('href'): return None
        try:
            link = canonical(base,n.attrs['href']); u = urlsplit(link)
            if u.scheme == 'https' and u.hostname == host and detail(name,link): return link
        except ValueError: pass
        return None
    results = {}
    for anchor in tree.root.nodes():
        link = link_for(anchor)
        if not link: continue
        title = ' '.join(anchor.parts()) if name == '리뷰노트' else ''
        node = anchor
        # Never borrow another campaign's deadline or counts.
        for _ in range(7):
            if node is None or node.tag in ('','html','body','main'): break
            nodes = list(node.nodes())
            links = {x for n in nodes if (x:=link_for(n))}
            if links != {link}: break
            text = ' '.join(node.parts()); dates = list(DATE.finditer(text)); counts = list(COUNT.finditer(text))
            if len(dates) != 1 or len(counts) != 1:
                node = node.parent; continue
            if CLOSED.search(text): break
            end = relative_deadline(dates[0].group(),today)
            a,b = recruitment_counts(counts[0].group().replace('선착순','신청',1))
            if name == '미블':
                # Prefer semantic title fields. Otherwise require a separate, short first text element.
                headings = [' '.join(n.parts()) for n in nodes if n.tag in ('h2','h3','h4','strong') or re.search(r'(?:^|[\s_-])(?:title|subject|name)(?:$|[\s_-])',n.attrs.get('class',''),re.I)]
                parts = anchor.parts()
                title = next((v for v in headings if 2<=len(v)<=150 and not DATE.search(v) and not COUNT.search(v)), '')
                if not title and len(parts)>=3 and 2<=len(parts[0])<=100: title=parts[0]
            if not end or a is None or not b or not 2<=len(title)<=150 or DATE.search(title) or COUNT.search(title): break
            if title in ('더보기','신청하기','상세보기'): break
            start = text.find(title)
            benefit = text[start+len(title):dates[0].start()].strip() if 0<=start<dates[0].start() else ''
            images = [canonical(base,n.attrs.get('src','')) for n in nodes if n.tag=='img' and n.attrs.get('src') and not re.search(r'icon|badge|logo',n.attrs.get('src',''),re.I)]
            results[link] = dict(title=title,deadline=end,applicants=a,capacity=b,benefit=benefit[:180],text=text,image=next((i for i in images if i.startswith('https://')),''))
            break
    return results
