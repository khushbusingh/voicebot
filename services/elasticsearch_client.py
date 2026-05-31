from typing import List, Optional
from elasticsearch import Elasticsearch
from .utils import log
from config import ELASTICSEARCH_URL, ELASTICSEARCH_INDEX, MAX_ES_SIZE, TIME_RANGE

def _build_query(service: Optional[str], level: Optional[str], keywords: Optional[List[str]], since: Optional[str]):
    must = []
    if service:
        must.append({"term": {"service.keyword": service}})
    if level:
        must.append({"term": {"level.keyword": level}})
    if keywords:
        for kw in keywords:
            must.append({"match_phrase": {"message": kw}})
    time_filter = {"range": {"@timestamp": {"gte": since or TIME_RANGE}}}
    return {"bool": {"must": must, "filter": [time_filter]}}

def fetch_logs(service: Optional[str]=None, level: Optional[str]=None, keywords: Optional[List[str]]=None,
               since: Optional[str]=None, size: int=MAX_ES_SIZE) -> List[dict]:
    es = Elasticsearch(ELASTICSEARCH_URL)
    query = _build_query(service, level, keywords, since)
    resp = es.search(index=ELASTICSEARCH_INDEX, query=query, size=size, sort=[{"@timestamp": "asc"}])
    hits = resp.get("hits", {}).get("hits", [])
    docs = [h.get("_source", {}) for h in hits]
    log(f"ES fetched {len(docs)} docs")
    return docs
