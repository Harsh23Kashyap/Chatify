"""Known provider pages inspected during development. No live requests or key creation."""
import copy,re
PAGES={
 'pubmed':{'name':'PubMed','page':'https://www.ncbi.nlm.nih.gov/books/NBK25501/','docs':'https://eutilities.github.io/site/API_Key/usageandkey/','key_required':False,'source':{'id':'pubmed','label':'PubMed','type':'pubmed'}},
 'openalex':{'name':'OpenAlex','page':'https://developers.openalex.org/api-reference/introduction','docs':'https://developers.openalex.org/guides/authentication','key_page':'https://openalex.org/settings/api','key_required':False,'key_optional':True},
 'arxiv':{'name':'arXiv','page':'https://info.arxiv.org/help/api/index.html','docs':'https://info.arxiv.org/help/api/user-manual.html','key_required':False,'source':{'id':'arxiv','label':'arXiv','type':'arxiv'}},
 'crossref':{'name':'Crossref','page':'https://www.crossref.org/documentation/retrieve-metadata/rest-api/','key_required':False,'source':{'id':'crossref','label':'Crossref','type':'crossref'}},
 'wikipedia':{'name':'Wikipedia','page':'https://www.mediawiki.org/wiki/API:Main_page','key_required':False,'source':{'id':'wikipedia','label':'Wikipedia','type':'wikipedia','lang':'en'}},
 'brave':{'name':'Brave Search','page':'https://brave.com/search/api/','key_required':True,'docs':'https://api-dashboard.search.brave.com/documentation/services/web-search','key_page':'https://api-dashboard.search.brave.com/register'},
 'open-meteo':{'name':'Open-Meteo','page':'https://open-meteo.com/en/docs','key_required':False},
 'openrouteservice':{'name':'openrouteservice','page':'https://api.openrouteservice.org/','docs':'https://api.openrouteservice.org/','key_page':'https://openrouteservice.org/dev/#/signup','key_required':True},
 'mapbox':{'name':'Mapbox','page':'https://www.mapbox.com/','docs':'https://docs.mapbox.com/accounts/guides/tokens/','key_page':'https://docs.mapbox.com/accounts/guides/tokens/','key_required':True},
}
ALIASES={'openalexworksapi':'openalex','crossrefrestapi':'crossref','pubmedandthencbientrezeutilities':'pubmed'}
def enrich(items):
 result=copy.deepcopy(items)
 for item in result:
  for field in ('provider_page','docs_url','key_url','key_required'):item.pop(field,None)
  name=re.sub(r'[^a-z0-9]','',str(item.get('service') or item.get('name','')).lower())
  name=ALIASES.get(name,name)
  for key,info in PAGES.items():
   if name in {re.sub(r'[^a-z0-9]','',key),re.sub(r'[^a-z0-9]','',info['name'].lower())}:
    item['provider_page']=info['page'];
    if key in ('brave','openalex','pubmed','arxiv','crossref','wikipedia'):item['connector']=key
    item['key_required']=info['key_required'];item['docs_url']=info.get('docs',info['page']);item['key_url']=info.get('key_page',info['page']) if info['key_required'] or info.get('key_optional') else '';break
 return result
def helper_kind(kind):return 'search' if re.fullmatch(r'search_[a-z0-9_]{1,60}',kind or '') else kind

def check_description(pick):
 service=re.sub(r'[^a-z0-9]','',str(pick.get('service','')).lower())
 for field in ('what','reason'):
  text=str(pick.get(field,'')).strip()
  if len(text)<40 or len(text.split())<7 or re.sub(r'[^a-z0-9]','',text.lower())==service:raise ValueError('API '+field+' must be a useful sentence, not only a service name or short label')

def _norm(value):return re.sub(r'[^a-z0-9]','',str(value or '').lower())

def _configured(pick,sources):
 """True only when an actual saved source matches this recommendation.
 A recommendation, helper draft or provider page is never a configured source."""
 connector=_norm(pick.get('connector'))
 names={_norm(pick.get('service')),_norm(pick.get('name'))}- {''}
 for source in sources or []:
  if not isinstance(source,dict):continue
  if connector=='brave' and source.get('type')=='web_search' and 'brave' in (source.get('providers') or [source.get('provider')]):return True
  if connector and connector not in ('httpjson','customapi','python','localfiles') and _norm(source.get('type'))==connector:return True
  if names & {_norm(source.get('label')),_norm(source.get('id'))}:return True
 return False

def annotate_source_status(raw):
 """Server-derived truth about each recommendation, recomputed on validation
 so a draft cannot claim a recommended service is configured when sources
 does not contain it (issue #20: sources: [] saved silently)."""
 if not isinstance(raw,dict) or 'api_suggestions' not in raw:return raw
 sources=raw.get('sources')
 for pick in raw.get('api_suggestions') or []:
  if not isinstance(pick,dict):continue
  service=str(pick.get('service') or pick.get('name') or 'This service')
  if not isinstance(sources,list):
   pick['source_status']='Not checked in this section draft: whether '+service+' is saved as a source is decided by the sources section.'
  elif _configured(pick,sources):
   pick['source_status']='Configured as a source in this draft. Access, keys and reachability are not tested.'
  else:
   pick['source_status']=('Not configured: '+service+' was recommended but not saved as a usable source, '
    'and its helper draft is inert. To use it, add it as a Custom API source with the exact endpoint URL '
    'from the provider documentation (Configuration > Sources and APIs > Add Custom API source), '
    'or select a built-in connector. Until then this app has no evidence from '+service+'.')
 return raw

_CONFIGURED_CLAIM=re.compile(r'\bconfigured\s+(?!sources?\b)[A-Za-z]',re.I)
def scrub_configured_claims(raw):
 """With no sources saved, generated copy must not claim configured content
 (issue #20 app 5: 'configured Chicago municipal code sections'). Replace the
 claim with wording that stays truthful after a source is added later."""
 if not isinstance(raw,dict) or raw.get('sources'):return raw
 prompt=raw.get('prompt')
 if isinstance(prompt,dict):
  if isinstance(prompt.get('answer_note'),str) and _CONFIGURED_CLAIM.search(prompt['answer_note']):
   prompt['answer_note']='Answers need a configured source; if none is configured yet, add one in Configuration > Sources and APIs.'
  if isinstance(prompt.get('no_evidence'),str) and _CONFIGURED_CLAIM.search(prompt['no_evidence']):
   prompt['no_evidence']='I could not find that. If no source is configured for this app yet, add one in Configuration > Sources and APIs.'
 texts=(raw.get('pipeline_prompts') or {}).get('text') if isinstance(raw.get('pipeline_prompts'),dict) else None
 if isinstance(texts,dict):
  for stage,text in list(texts.items()):
   if isinstance(text,str) and _CONFIGURED_CLAIM.search(text):
    sentences=re.split(r'(?<=[.!?])\s+',text)
    texts[stage]=' '.join(
     'Answer only from sources that are actually configured; if none is configured, say so plainly.'
     if _CONFIGURED_CLAIM.search(sentence) else sentence for sentence in sentences)
 return raw

def complete_drafts(raw,require_helpers=True,activate_sources=True):
 """Complete generated API setup without activating code or making requests."""
 from . import generators
 raw=copy.deepcopy(raw);raw['api_suggestions']=enrich(raw.get('api_suggestions',[]))
 for i,pick in enumerate(raw['api_suggestions']):
  if not str(pick.get('service','')).strip():raise ValueError('API recommendations must name a concrete service pick')
  helper=pick.get('helper')
  if require_helpers and not helper:raise ValueError('Missing independent code helper for API '+pick['service'])
  if helper:
   helper['code'],_repairs=generators.repair_helper_contract('search',helper['code'])
   ok,problems=generators.review_code('search',helper['code'])
   if not ok:raise ValueError(generators.helper_contract_message('API helper contract','API recommendations',problems))
   if 'helper_drafts' in raw and pick.get('selected',True):raw['helper_drafts']['search_api_'+str(i+1)]=copy.deepcopy(helper)
  if activate_sources and 'sources' in raw and pick.get('selected',True) and not pick.get('key_required',True):
   info=next((x for x in PAGES.values() if x['page']==pick.get('provider_page')),None)
   if info and info.get('source') and not any(s.get('type')==info['source']['type'] for s in raw['sources']):raw['sources'].append(copy.deepcopy(info['source']))
 # Recommendations outside the known catalog (SEC, city code, ...) have no
 # verified endpoint to activate, and model-invented URLs stay out of sources.
 # Say that plainly on each pick instead of silently saving sources: [].
 scrub_configured_claims(raw)
 return annotate_source_status(raw)
