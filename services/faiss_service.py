import os, pickle
from typing import List
import faiss, numpy as np
from config import FAISS_INDEX_PATH
from .utils import log

META_PATH = FAISS_INDEX_PATH + ".pkl"
INDEX_PATH = FAISS_INDEX_PATH + ".index"

class FaissStore:
    def __init__(self):
        self.texts: List[str] = []
        self.index = None
        self.dim = None
        self._load()

    def _load(self):
        if os.path.exists(INDEX_PATH) and os.path.exists(META_PATH):
            self.index = faiss.read_index(INDEX_PATH)
            with open(META_PATH, "rb") as f:
                data = pickle.load(f)
                self.texts = data.get("texts", [])
                self.dim = data.get("dim")
            log(f"FAISS loaded: {len(self.texts)} texts, dim={self.dim}")
        else:
            log("FAISS: starting empty store")

    def _save(self):
        if self.index is None:
            return
        faiss.write_index(self.index, INDEX_PATH)
        with open(META_PATH, "wb") as f:
            pickle.dump({"texts": self.texts, "dim": self.dim}, f)
        log(f"FAISS saved: {len(self.texts)} texts")

    def add_texts_with_vectors(self, texts: List[str], vectors: List[List[float]]):
        import numpy as _np
        arr = _np.array(vectors, dtype="float32")
        if self.index is None:
            self.dim = arr.shape[1]
            self.index = faiss.IndexFlatL2(self.dim)
        elif arr.shape[1] != self.dim:
            raise ValueError(f"Embedding dim mismatch: got {arr.shape[1]}, expected {self.dim}")
        self.index.add(arr)
        self.texts.extend(texts)
        self._save()

    def search(self, query_vec: List[float], k: int=5) -> List[str]:
        if self.index is None or len(self.texts) == 0:
            return []
        q = np.array([query_vec], dtype="float32")
        D, I = self.index.search(q, k)
        out = []
        for idx in I[0]:
            if idx == -1:
                continue
            if idx < len(self.texts):
                out.append(self.texts[idx])
        return out

faiss_store = FaissStore()
