import os,re,time
from urllib.parse import urlparse,unquote
import requests
from bs4 import BeautifulSoup
from fastapi import FastAPI,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from datetime import datetime,timezone

app=FastAPI(title='Ready Meals Lookup v2')
app.add_middleware(CORSMiddleware,allow_origins=[x.strip() for x in os.getenv('ALLOWED_ORIGINS','').split(',') if x.strip()],allow_methods=['GET','POST'],allow_headers=['Content-Type'])
S=requests.Session();S.headers.update({'User-Agent':'Mozilla/5.0 (compatible; ReadyMeals/2.0)'})
class Lookup(BaseModel):
 store:str
 name:str=Field(min_length=3,max_length=140)
 url:str|None=None

def allowed(url,store):
 p=urlparse(url)
 return p.scheme=='https' and p.hostname=={'Waitrose':'www.waitrose.com','Ocado':'www.ocado.com'}[store] and (p.path.startswith('/ecom/products/') if store=='Waitrose' else p.path.startswith('/products/'))

def jina_headers():
 h={'Accept':'text/plain','X-Retain-Images':'none'}
 if os.getenv('JINA_API_KEY'):h['Authorization']='Bearer '+os.environ['JINA_API_KEY']
 return h

def search_url(store,name):
 # Jina Search requires an API key. No guessed URLs.
 if not os.getenv('JINA_API_KEY'):raise ValueError('Name search needs a JINA_API_KEY. For now, paste the exact supermarket product URL.')
 domain={'Waitrose':'waitrose.com/ecom/products/','Ocado':'ocado.com/products/'}[store]
 r=S.get('https://s.jina.ai/'+requests.utils.quote('site:'+domain+' '+name,safe=''),headers=jina_headers(),timeout=20)
 if r.status_code!=200:raise ValueError('Search provider unavailable ('+str(r.status_code)+'). Paste a product URL.')
 urls=re.findall(r'https://(?:www\.)?(?:waitrose\.com|ocado\.com)/[^\s\]\)<>"\']+',r.text)
 for u in urls:
  u=u.rstrip('.,;')
  if allowed(u,store):return u
 raise ValueError('No verified product URL found. Paste the exact supermarket link.')

def extract(text):
 # Capture only the cooking section and fail closed if there is no substantial text.
 m=re.search(r'(?im)(?:^|\n)\s*(?:#{1,5}\s*)?(?:Cooking Info|Cooking guidelines)\s*[:\n]',text)
 if not m:m=re.search(r'Cooking Info|Cooking guidelines',text,re.I)
 if not m:raise ValueError('Cooking information not found in retrieved page')
 s=text[m.end():]
 end=re.search(r'(?im)(?:^|\n)\s*(?:#{1,5}\s*)?(?:Manufacturer.s Address|Recycling|Package type|Disclaimer|Ingredients|Frequently Asked Questions)\b',s)
 if end:s=s[:end.start()]
 s=s.strip()
 if len(s)<50 or not re.search(r'oven|microwave|air fry|hob|steam|grill',s,re.I):raise ValueError('Cooking instructions incomplete; not saving')
 if len(s)>6000:raise ValueError('Cooking section unusually long; check source manually')
 return s

def get_content(url,store):
 if not allowed(url,store):raise ValueError('Product URL does not match selected supermarket')
 # Jina Reader fetches the retailer page remotely; this avoids Render-to-retailer timeouts.
 r=S.get('https://r.jina.ai/'+url,headers=jina_headers(),timeout=35)
 if r.status_code!=200:raise ValueError('Reader service returned '+str(r.status_code))
 if len(r.content)>2_000_000:raise ValueError('Response too large')
 if re.search(r'(?i)captcha|access denied|enable javascript',r.text) and len(r.text)<1500:raise ValueError('Retailer page was blocked')
 return r.text

@app.get('/health')
def health():return {'status':'ok','retrieval':'jina-reader'}
@app.post('/lookup')
def lookup(item:Lookup):
 if item.store not in ('Waitrose','Ocado'):raise HTTPException(400,'Choose Waitrose or Ocado')
 try:
  url=(item.url or '').strip() or search_url(item.store,item.name)
  text=get_content(url,item.store)
  # Avoid silently matching an unrelated product. Check name against page title if present.
  titlematch=re.search(r'(?im)^Title:\s*(.+)$',text)
  title=titlematch.group(1).split('|')[0].strip() if titlematch else item.name
  wanted={x for x in re.findall(r'[a-z0-9]+',item.name.lower()) if len(x)>2 and x not in ('for','and','the','waitrose','partners')}
  found=set(re.findall(r'[a-z0-9]+',title.lower()))
  if wanted and len(wanted&found)/len(wanted)<0.6:raise ValueError('Product title mismatch; check the exact URL')
  instructions=extract(text)
  return {'name':title,'store':item.store,'url':url,'instructions':instructions,'checked':datetime.now(timezone.utc).isoformat(),'status':'needs_review'}
 except (ValueError,requests.RequestException) as e:raise HTTPException(422,str(e))
