import os,re,html,ipaddress,socket
from urllib.parse import urlparse,quote,unquote
import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field

app=FastAPI(title='Ready Meals Lookup')
origins=[x.strip() for x in os.getenv('ALLOWED_ORIGINS','').split(',') if x.strip()]
app.add_middleware(CORSMiddleware,allow_origins=origins,allow_methods=['GET','POST'],allow_headers=['Content-Type'])
S=requests.Session(); S.headers.update({'User-Agent':'Mozilla/5.0 (compatible; PersonalReadyMeals/1.0)'})
class Lookup(BaseModel):
    store:str
    name:str=Field(min_length=3,max_length=140)
    url:str|None=None

def allowed(url,store):
    p=urlparse(url)
    host={'Waitrose':'www.waitrose.com','Ocado':'www.ocado.com'}[store]
    return p.scheme=='https' and p.hostname==host and (p.path.startswith('/ecom/products/') if store=='Waitrose' else p.path.startswith('/products/'))

def get_page(url,store):
    if not allowed(url,store):raise ValueError('Not an approved supermarket product URL')
    r=S.get(url,timeout=14,allow_redirects=False)
    if r.status_code!=200:raise ValueError(f'Product page unavailable ({r.status_code})')
    if len(r.content)>3_000_000:raise ValueError('Product page too large')
    return BeautifulSoup(r.text,'html.parser')

def search_url(store,name):
    # Public search index is a fallback; it may block automated queries.
    domain={'Waitrose':'waitrose.com/ecom/products/','Ocado':'ocado.com/products/'}[store]
    query=f'site:{domain} "{name}"'
    r=S.get('https://www.google.com/search',params={'q':query,'num':8},timeout=12)
    if r.status_code!=200:raise ValueError('Product search unavailable; paste a product link instead')
    soup=BeautifulSoup(r.text,'html.parser')
    candidates=[]
    for a in soup.select('a[href]'):
        href=a.get('href','')
        if href.startswith('/url?q='):href=unquote(href[7:].split('&')[0])
        if allowed(href,store) and href not in candidates:candidates.append(href)
    if not candidates:raise ValueError('No matching product found. Paste the exact product URL.')
    return candidates[0]

def extract(soup,store):
    for el in soup(['script','style','nav','footer','header']):el.decompose()
    text=soup.get_text(' ',strip=True)
    # Capture the Cooking Info section; stop before manufacturer/recycling sections.
    start=re.search(r'Cooking Info|Cooking guidelines',text,re.I)
    if not start:raise ValueError('Cooking instructions not found on page')
    chunk=text[start.end():]
    end=re.search(r"Manufacturer.s Address|Recycling|Package type|Disclaimer|Ingredients",chunk,re.I)
    if end:chunk=chunk[:end.start()]
    chunk=re.sub(r'\s+',' ',chunk).strip()
    if len(chunk)<35:raise ValueError('Cooking instructions incomplete')
    # Keep original wording rather than guessing or manufacturing oven times.
    if len(chunk)>4500:chunk=chunk[:4500]+' [truncated: check source]'
    return chunk

@app.get('/health')
def health():return {'status':'ok'}
@app.post('/lookup')
def lookup(item:Lookup):
    if item.store not in ('Waitrose','Ocado'):raise HTTPException(400,'Choose Waitrose or Ocado')
    try:
        url=item.url.strip() if item.url else search_url(item.store,item.name)
        soup=get_page(url,item.store)
        title=(soup.title.get_text(' ',strip=True) if soup.title else item.name).split('|')[0].strip()
        # Require product title overlap to avoid silently accepting a different product.
        wanted={w for w in re.findall(r'[a-z0-9]+',item.name.lower()) if len(w)>2 and w not in {'for','the','and'}}
        got=set(re.findall(r'[a-z0-9]+',title.lower()))
        if wanted and len(wanted&got)/len(wanted)<0.65:raise ValueError('Possible wrong product match. Paste the exact product URL.')
        instructions=extract(soup,item.store)
        from datetime import datetime,timezone
        return {'name':title,'store':item.store,'url':url,'instructions':instructions,'checked':datetime.now(timezone.utc).isoformat(),'status':'needs_review'}
    except (requests.RequestException,ValueError) as exc:raise HTTPException(422,str(exc))
