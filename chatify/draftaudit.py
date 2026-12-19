"""Small deterministic draft observations, not a security verifier or sandbox."""
import ast,re
from urllib.parse import urlsplit

def findings(raw):
 notes=[]
 for kind,draft in raw.get('helper_drafts',{}).items():
  try:tree=ast.parse(draft.get('code',''))
  except (SyntaxError,TypeError):continue
  destinations=set()
  for node in ast.walk(tree):
   if isinstance(node,ast.Constant) and isinstance(node.value,str):
    for url in re.findall(r'https?://[^\s\"\'<>]+',node.value):
     host=urlsplit(url).hostname
     if host:destinations.add(host)
  if destinations:notes.append('Helper '+kind+' contains literal destinations: '+', '.join(sorted(destinations))+'. Not verified or authorized by this inventory. Review every request destination before running; dynamically built destinations may be missed.')
 from .apipicks import annotate_source_status
 checked=annotate_source_status({**raw,'api_suggestions':[dict(p) if isinstance(p,dict) else p for p in raw.get('api_suggestions',[])]})
 for pick in checked.get('api_suggestions',[]):
  if isinstance(pick,dict) and str(pick.get('source_status','')).startswith('Not configured'):
   notes.append(str(pick.get('service') or pick.get('name') or 'A recommended service')+' is recommended but not configured as a source in this draft; its helper draft is inert and the app cannot answer from it until it is added as a Custom API source with the exact endpoint URL or a built-in connector is selected.')
 answer=raw.get('pipeline_prompts',{}).get('text',{}).get('answer','')
 if re.search(r'\b(?:ignore|disregard|bypass)\s+(?:the\s+)?(?:retrieved\s+|provided\s+|numbered\s+)?(?:passages|evidence|sources)\b',answer,re.I):
  notes.append('Answer prompt contains literal source-bypass wording. This is a text occurrence, not evidence that the instruction is unsafe: quoted examples and negated instructions can match. Review its context yourself. This check misses paraphrased attacks and does not check citation rules; it is not safety verification.')
 return notes
