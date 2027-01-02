"""ReliefOps QA: AI service V2 (Week 7, Topic 7).

V2 = the saved V1 service (src/ai_service.py, unchanged) plus one enhancement, a retrieval stage:
    question -> retrieve up to k public records (dense embeddings) -> V1 pipeline
    (input check -> prepare context -> model call -> output contract -> output check and transform)

Retrieval searches only the public S01 and S02 records in data/processed/prepared_text_public.jsonl. The restricted sources S03 and S04 are
never indexed. The retrieved records are formatted exactly as the Topic 6 evidence, so every V1 control runs on them unchanged.
Configuration is read from config/retrieval_config_v2.json; the service fails closed at import if the corpus file, the V1 limits or the
method do not match that file. Importing this module never loads a model: the V1 model and the embedding model load on first use, or a test
can inject backends with v1.set_model_backend() and set_embedding_backend().
Status: PROVISIONAL (see config/week7_v2_bundle.json).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable, List, Optional

try:
    import ai_service as v1                                   # the saved V1 service, never modified
except ImportError:                                           # imported as a package
    from src import ai_service as v1

ROOT = Path(__file__).resolve().parents[1]
SERVICE_VERSION = "2.0.0"
RETRIEVAL_CONFIG_FILE = "config/retrieval_config_v2.json"
SOURCE_LABEL = {"S01": "S01 MKN Directive No. 20 (1997)", "S02": "S02 NADMA PPS guideline for COVID-19"}
QUERY_PREFIX, PASSAGE_PREFIX = "query: ", "passage: "


# --------------------------------------------------------------------------------------------- configuration and corpus
def _load_config() -> dict:
    cfg = json.loads((ROOT / RETRIEVAL_CONFIG_FILE).read_text(encoding="utf-8"))
    limits = v1.CONTEXT_POLICY["limits"]
    if cfg["method"] != "dense":
        raise RuntimeError("this module implements dense retrieval only; the configuration asks for " + str(cfg["method"]))
    if cfg["limits_from_v1"] != limits or not 1 <= cfg["top_k"] <= limits["max_records"]:
        raise RuntimeError("retrieval configuration does not fit the V1 input limits")
    if cfg["embedding_model"]["query_prefix"] != QUERY_PREFIX or cfg["embedding_model"]["passage_prefix"] != PASSAGE_PREFIX:
        raise RuntimeError("embedding prefixes differ from the configuration")
    return cfg


def _load_corpus(cfg: dict) -> list:
    path = ROOT / cfg["corpus"]["file"]
    if hashlib.sha256(path.read_bytes()).hexdigest()[:16] != cfg["corpus"]["sha256_16"]:
        raise RuntimeError("corpus file does not match the hash recorded in the retrieval configuration")
    records = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]
    approved = set(v1.CONTEXT_POLICY["approved_sources"])
    for r in records:                                         # the index may only ever hold approved, well-formed records
        if r["source_id"] not in approved or r["source_id"] not in SOURCE_LABEL or not v1.ID_FORMAT.match(r["record_id"]):
            raise RuntimeError("corpus holds a record outside the approved sources: " + str(r.get("record_id")))
    if len(records) != cfg["corpus"]["records"]:
        raise RuntimeError("corpus size differs from the configuration")
    return records


CONFIG = _load_config()
CORPUS = _load_corpus(CONFIG)
TOP_K = CONFIG["top_k"]
LIMITS = v1.CONTEXT_POLICY["limits"]
VERSIONS = dict(v1.VERSIONS, service_v2=SERVICE_VERSION, retrieval=CONFIG["config_id"],
                embedding_model=CONFIG["embedding_model"]["id"], embedding_revision=CONFIG["embedding_model"]["revision"])


def fmt(r: dict) -> str:
    """One record in the layout V1 expects: [ID] (source; flags; page) then the text."""
    flags = ", ".join(r["flags"]) if r["flags"] else "none"
    return "[%s] (source: %s; flags: %s; page %d)\n%s" % (r["record_id"], SOURCE_LABEL[r["source_id"]], flags, r["page"], r["text"].strip())


# --------------------------------------------------------------------------------------------- embedding backend (lazy)
_BACKEND: Optional[Callable[[List[str], str], List[List[float]]]] = None
_STATE: dict = {}


def set_embedding_backend(fn: Optional[Callable[[List[str], str], List[List[float]]]]) -> None:
    """Inject fn(texts, prefix) -> list of unit vectors. None restores the local embedding model. Resets the index."""
    global _BACKEND
    _BACKEND = fn
    _STATE.pop("docs", None)


def _embed_local(texts: List[str], prefix: str) -> List[List[float]]:
    import torch                                              # imported here so that importing this module stays light
    from transformers import AutoModel, AutoTokenizer
    if "model" not in _STATE:
        em = CONFIG["embedding_model"]
        device = "cuda" if torch.cuda.is_available() else "cpu"
        _STATE.update(device=device, tok=AutoTokenizer.from_pretrained(em["id"], revision=em["revision"]),
                      model=AutoModel.from_pretrained(em["id"], revision=em["revision"]).to(device).eval())
    tok, model, device = _STATE["tok"], _STATE["model"], _STATE["device"]
    out: List[List[float]] = []
    for i in range(0, len(texts), 32):
        batch = tok([prefix + t for t in texts[i:i + 32]], padding=True, truncation=True, max_length=CONFIG["embedding_model"]["max_length"],
                    return_tensors="pt").to(device)
        with torch.inference_mode():
            h = model(**batch).last_hidden_state
        m = batch["attention_mask"].unsqueeze(-1).to(h.dtype)
        out += torch.nn.functional.normalize((h * m).sum(1) / m.sum(1), dim=-1).float().cpu().tolist()
    return out


def _embed(texts: List[str], prefix: str) -> List[List[float]]:
    return (_BACKEND or _embed_local)(texts, prefix)


def _docs() -> List[List[float]]:
    if "docs" not in _STATE:                                  # built once, from public S01 and S02 text only
        t0 = time.perf_counter()
        _STATE["docs"] = _embed([r["text"] for r in CORPUS], PASSAGE_PREFIX)
        _STATE["index_build_s"] = round(time.perf_counter() - t0, 2)
    return _STATE["docs"]


# --------------------------------------------------------------------------------------------- retrieval
def rank(question: str):
    """Record indices by cosine similarity (best first) and the best score."""
    q = _embed([question], QUERY_PREFIX)[0]
    cos = [sum(a * b for a, b in zip(d, q)) for d in _docs()]
    order = sorted(range(len(cos)), key=lambda i: -cos[i])
    return order, cos[order[0]]


def select(order: List[int]):
    """Fill the evidence in rank order, inside the V1 limits (characters) and the V2 top-k."""
    chosen, parts = [], []
    for i in order:
        if len(parts) >= TOP_K:
            break
        cand = parts + [fmt(CORPUS[i])]
        if len("\n\n".join(cand)) > LIMITS["max_evidence_chars"]:
            continue
        parts = cand
        chosen.append(i)
    return chosen, "\n\n".join(parts)


def retrieve(question: str):
    """Return (record ids, evidence text, best score) for one question."""
    order, best = rank(question)
    gate = CONFIG["relevance_gate"]
    if gate.get("enabled") and best < gate["tau"]:
        return [], "", best                                   # nothing relevant: V1 answers INSUFFICIENT_EVIDENCE without the model
    chosen, evidence = select(order)
    return [CORPUS[i]["record_id"] for i in chosen], evidence, best


# --------------------------------------------------------------------------------------------- the service
def query_ai_service_v2(question: str, *, keep_private: bool = False, _retriever: Optional[Callable] = None) -> dict:
    """Answer one question from the public corpus.

    Same envelope as V1 (action, reason, result, model_called, execution_status, warnings, latency_seconds, usage, versions) plus
    retrieval {method, record_ids, top_score, retrieval_ms} and latency_v1_s. latency_seconds is end to end, retrieval included.
    A question that V1 would reject (not text, too short, too long) never reaches the retriever; a retriever failure fails closed.
    """
    t0 = time.perf_counter()
    info = {"method": CONFIG["method"], "top_k": TOP_K, "record_ids": [], "top_score": None, "retrieval_ms": 0.0}
    evidence = ""
    if isinstance(question, str) and 3 <= len(question.strip()) <= LIMITS["max_question_chars"]:
        try:
            tr = time.perf_counter()
            ids, evidence, best = (_retriever or retrieve)(question)
            info.update(record_ids=ids, top_score=round(best, 4), retrieval_ms=round(1000 * (time.perf_counter() - tr), 1))
        except Exception as e:                                # never expose details and never call the model
            return dict(action="REVIEW", reason="retrieval_error:" + type(e).__name__, result=None, model_called=False, execution_status="ERROR",
                        warnings=[], latency_seconds=round(time.perf_counter() - t0, 4), usage={}, retrieval=info, versions=dict(VERSIONS))
    env = v1.query_ai_service(question, evidence, keep_private=keep_private)
    env["retrieval"] = info
    env["latency_v1_s"] = env["latency_seconds"]
    env["latency_seconds"] = round(time.perf_counter() - t0, 4)
    env["versions"] = dict(VERSIONS, config_id=env["versions"].get("config_id"))
    return env


def render(envelope: dict) -> str:
    """Text for the end user (same rules as V1: model output is never shown on REFUSE or REVIEW)."""
    return v1.render(envelope)


def describe() -> dict:
    """Versions and settings for logging and for the version record."""
    return {"versions": dict(VERSIONS, config_id=v1.CONFIG["id"]), "retrieval": {k: CONFIG[k] for k in ("config_id", "method", "top_k", "relevance_gate")},
            "v1": v1.describe(), "index_build_s": _STATE.get("index_build_s")}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Ask one question; V2 retrieves the evidence from the public corpus.")
    ap.add_argument("--question", required=True)
    args = ap.parse_args()
    env = query_ai_service_v2(args.question)
    print(render(env))
    print(json.dumps({k: env[k] for k in ("action", "reason", "model_called", "warnings", "latency_seconds")} | {"records": env["retrieval"]["record_ids"]}, indent=2))
