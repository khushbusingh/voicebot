from typing import List
import google.generativeai as genai
from config import GEMINI_API_KEY, EMBEDDING_MODEL
from .utils import log

if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not set")

genai.configure(api_key=GEMINI_API_KEY)

def get_embeddings(texts: List[str]) -> List[list]:
    out = []
    for t in texts:
        content = t if (t and t.strip()) else " "
        resp = genai.embed_content(model=EMBEDDING_MODEL, content=content)
        emb = resp.get("embedding")
        if not emb:
            raise RuntimeError("No embedding returned from Gemini")
        out.append(emb)
    log(f"Embedded {len(out)} texts")
    return out
