import os,re,time
from urllib.parse import urlparse,unquote
from datetime import datetime,timezone
import requests
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field

app=FastAPI(title='Ready Meals API v4')
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv('ALLOWED_ORIGINS','').split(',') if x.strip()],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
S=requests.Session();S.headers.update({'User-Agent':'Mozilla/5.0 (compatible; ReadyMeals/4.0)'})
CACHE={}
class Lookup(BaseModel):
 store:str
 name:str=Field(min_length=3,max_length=140)
 url:str|None=None

def allowed(url,store):
 p=urlparse(url)
 return p.scheme=='https' and p.hostname=={'Waitrose':'www.waitrose.com','Ocado':'www.ocado.com'}[store] and (p.path.startswith('/ecom/products/') if store=='Waitrose' else p.path.startswith('/products/'))
def headers():
 h={'Accept':'text/plain'}
 if os.getenv('JINA_API_KEY'):h['Authorization']='Bearer '+os.environ['JINA_API_KEY']
 return h

def search_url(store,name):
 if not os.getenv('JINA_API_KEY'):raise ValueError('Name search requires JINA_API_KEY; use exact product URL')
 key=(store,re.sub(r'\s+',' ',name.strip().lower()))
 if key in CACHE:return CACHE[key]
 domain={'Waitrose':'waitrose.com/ecom/products/','Ocado':'ocado.com/products/'}[store]
 query='site:'+domain+' '+name
 for attempt in range(2):
  try:
   r=S.get('https://s.jina.ai/'+requests.utils.quote(query,safe=''),headers=headers(),timeout=(5,12))
   if r.status_code==200:
    for u in re.findall(r'https://(?:www\.)?(?:waitrose\.com|ocado\.com)/[^\s\]\)<>"\']+',r.text):
     u=u.rstrip('.,;')
     if allowed(u,store):CACHE[key]=u;return u
  except requests.RequestException:pass
  if attempt==0:time.sleep(1)
 try:
  from bs4 import BeautifulSoup
  r=S.get('https://www.google.com/search',params={'q':query,'num':10},timeout=(5,10))
  if r.status_code==200:
   for a in BeautifulSoup(r.text,'html.parser').select('a[href]'):
    u=a['href']
    if u.startswith('/url?q='):u=unquote(u[7:].split('&')[0])
    if allowed(u,store):CACHE[key]=u;return u
 except requests.RequestException:pass
 raise ValueError('Product search unavailable; paste exact product URL')

def extract(t):
 m=re.search(r'Cooking Info|Cooking guidelines',t,re.I)
 if not m:raise ValueError('Cooking information not found')
 s=t[m.end():]
 end=re.search(r'(?im)(?:^|\n)\s*(?:#{1,5}\s*)?(?:Manufacturer.s Address|Recycling|Package type|Disclaimer|Ingredients|Frequently Asked Questions)\b',s)
 if end:s=s[:end.start()]
 s=s.strip()
 if len(s)<50 or len(s)>6000 or not re.search(r'oven|microwave|air fry|hob|steam|grill',s,re.I):raise ValueError('Cooking instructions incomplete')
 return s

def image_from_page(t,title):
 # Fail closed: only choose an image whose ALT TEXT substantially matches the product name.
 wanted={w for w in re.findall(r'[a-z0-9]+',title.lower()) if len(w)>2 and w not in {'for','the','and','waitrose','partners'}}
 for alt,url in re.findall(r'!\[([^\]]*)\]\((https://[^\s)]+)',t):
  p=urlparse(url);host=(p.hostname or '').lower()
  if p.scheme!='https' or not any(k in host for k in ('waitrose','wtrecom','ocado')):continue
  if any(k in url.lower() for k in ('logo','banner','icon','sprite')):continue
  words=set(re.findall(r'[a-z0-9]+',alt.lower()))
  if wanted and len(wanted&words)/len(wanted)>=0.7:return url.rstrip('.,;')
 return None

@app.get('/health')
def health():return {'status':'ok','version':'v4-photo-validation'}
@app.post('/lookup')
def lookup(item:Lookup):
 if item.store not in ('Waitrose','Ocado'):raise HTTPException(400,'Invalid supermarket')
 try:
  url=(item.url or '').strip() or search_url(item.store,item.name)
  if not allowed(url,item.store):raise ValueError('Invalid product URL')
  r=S.get('https://r.jina.ai/'+url,headers=headers(),timeout=(5,35))
  if r.status_code!=200:raise ValueError('Reader HTTP '+str(r.status_code))
  if len(r.content)>2_000_000:raise ValueError('Page too large')
  t=r.text;mt=re.search(r'(?im)^Title:\s*(.+)$',t)
  title=mt.group(1).split('|')[0].strip() if mt else item.name
  wanted={w for w in re.findall(r'[a-z0-9]+',item.name.lower()) if len(w)>2 and w not in ('for','and','the','waitrose','partners')}
  got=set(re.findall(r'[a-z0-9]+',title.lower()))
  if wanted and len(wanted&got)/len(wanted)<0.6:raise ValueError('Product name mismatch; verify URL')
  return {'name':title,'store':item.store,'url':url,'instructions':extract(t),'image_url':image_from_page(t,title),'checked':datetime.now(timezone.utc).isoformat(),'status':'needs_review'}
 except (ValueError,requests.RequestException) as e:raise HTTPException(422,str(e))
