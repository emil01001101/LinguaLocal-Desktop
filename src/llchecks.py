"""Deterministic fact checks between a source message and a model output.

Links and e-mail addresses must survive verbatim (hard error). Numbers and
currencies are compared heuristically, so a mismatch is only a warning.
"""
import re
from collections import Counter

LINK=re.compile(r'(?i)\b(?:https?://|www\.)[^\s<>"\'«»]+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+')
NUMBER=re.compile(r'\d+(?:[.,:/\-]\d+)*')
# Position in each list is the value. Alternatives are separated by "|".
NUMBER_WORDS={
    'Romanian':'zero unu|un|una|o doi|două|doua trei patru cinci șase|sase șapte|sapte opt nouă|noua zece unsprezece doisprezece|douăsprezece'.split(),
    'English':'zero one two three four five six seven eight nine ten eleven twelve'.split(),
    'Spanish':'cero uno|un|una dos tres cuatro cinco seis siete ocho nueve diez once doce'.split(),
    'Catalan':'zero un|u|una dos|dues tres quatre cinc sis set vuit nou deu onze dotze'.split()}
MONTHS={
    'Romanian':'ianuarie februarie martie aprilie mai iunie iulie august septembrie octombrie noiembrie decembrie'.split(),
    'English':'january february march april may june july august september october november december'.split(),
    'Spanish':'enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre'.split(),
    'Catalan':'gener febrer març abril maig juny juliol agost setembre octubre novembre desembre'.split()}
CURRENCIES={
    'EUR':r'€|\b(?:eur|euro|euros)\b',
    'RON':r'\b(?:ron|lei|leu)\b',
    'USD':r'\$|\b(?:usd|dollars?|dolari?|dólar(?:es)?|dòlars?)\b',
    'GBP':r'£|\b(?:gbp|pounds?|libras?|lliur(?:a|es)|lire sterline)\b'}

def links(text):
    return Counter(m.group().rstrip('.,;:!?)]}') for m in LINK.finditer(text))

def check_links(src,out):
    wanted,found=links(src),links(out)
    lost=list((wanted-found).elements());added=list((found-wanted).elements())
    if lost:raise ValueError('Keep these links or addresses exactly: '+', '.join(lost))
    if added:raise ValueError('Invented link or address: '+', '.join(added))

def numbers(text):
    """Multiset of numeric values, tolerant of locale separators."""
    result=Counter()
    for token in NUMBER.findall(LINK.sub(' ',text)):
        for part in re.split(r'[:/\-]',token):
            if re.fullmatch(r'\d{1,3}(?:([.,])\d{3})(?:\1\d{3})*(?:(?!\1)[.,]\d{1,2})?',part):
                # 1.500 / 1,500 / 1.500,50 : drop grouping, keep decimals.
                group=re.search(r'[.,]',part).group()
                part=part.replace(group,'').replace(',','.')
                pieces=[part]
            elif re.fullmatch(r'\d+[.,]\d+',part):pieces=[part.replace(',','.')]
            else:pieces=re.split(r'[.,]',part)          # dates such as 12.05.2027
            for p in pieces:
                if '.' in p:p=p.rstrip('0').rstrip('.')
                result[p.lstrip('0') if p.lstrip('0')[:1] not in ('','.') else '0'+p.lstrip('0')]+=1
    return result

def has_word(text,alternatives):
    return re.search(r'(?i)(?<!\w)(?:'+alternatives+r')(?!\w)',text) is not None

def number_problems(src,out,dest):
    def as_date(match):
        # "12.05" is a date, not a decimal, when the result spells that month.
        month=int(match[2])
        if dest in MONTHS and 1<=month<=12 and has_word(out,MONTHS[dest][month-1]):return match[1]+'/'+match[2]
        return match[0]
    src=re.sub(r'(?<![\d.,])(\d{1,2})\.(\d{2})(?![.,]?\d)',as_date,src)
    wanted,found=numbers(src),numbers(out)
    missing=wanted-found;added=found-wanted
    afternoon=has_word(out,r'p\.?\s?m\.?|de la tarde|de la noche|de la tarda|del vespre|după-amiaza|seara')
    morning=re.search(r'(?i)\d\s*[ap]\.?m\b',src) is not None
    for value in list(missing):
        if not value.isdigit():continue
        n=int(value)
        if n<=12 and dest in NUMBER_WORDS and has_word(out,NUMBER_WORDS[dest][n]):
            del missing[value]                              # "2" -> "dos"
        elif 13<=n<=23 and afternoon and added[str(n-12)]:
            del missing[value];added[str(n-12)]-=1          # 18:00 -> 6 pm
        elif 1<=n<=11 and morning and added[str(n+12)]:
            del missing[value];added[str(n+12)]-=1          # 6 pm -> 18:00
        elif 1<=n<=12 and dest in MONTHS and has_word(out,MONTHS[dest][n-1]):
            del missing[value]                              # 12.05 -> 12 May
    if '0' in missing and re.search(r'\d[:.]00(?!\d)',src):del missing['0']   # 18:00 -> 18
    if '0' in added and re.search(r'\d[:.]00(?!\d)',out):del added['0']
    for value in list(added):
        if value.isdigit() and int(value)<=12 and any(has_word(src,w[int(value)]) for w in NUMBER_WORDS.values()):
            del added[value]                                # "două" -> "2"
    problems=[]
    if +missing:problems.append('number missing or changed: '+', '.join(sorted(+missing)))
    if +added:problems.append('number not in the original: '+', '.join(sorted(+added)))
    return problems

def currency_problems(src,out):
    def found(text):return {code for code,pattern in CURRENCIES.items() if re.search('(?i)'+pattern,LINK.sub(' ',text))}
    if found(src)!=found(out):
        return ['currency differs (original: %s, result: %s)'%(', '.join(sorted(found(src))) or 'none',', '.join(sorted(found(out))) or 'none')]
    return []

def fact_warnings(src,out,dest):
    return number_problems(src,out,dest)+currency_problems(src,out)
