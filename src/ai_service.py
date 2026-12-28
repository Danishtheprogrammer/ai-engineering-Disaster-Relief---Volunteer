"""ReliefOps QA: integrated AI service (Week 6, Topic 6).

One callable, query_ai_service(question, evidence), runs five stages:
    input check -> prepare context -> model call -> output contract -> output check (+ transform)

Scope: static, approved evidence only (sources S01 and S02). No retrieval, no network calls after the model is loaded.
Configuration is read from files in this repository, so a change in behaviour shows up as a change in a versioned file:
    config/context_policy_v1.json, config/integration_configs_v1.json, prompts/prompt_v3_decomposed.txt

Importing this module never loads the model. The model is loaded on the first call that needs it (Route B: open weights,
transformers, GPU), or a test can inject a backend with set_model_backend().
Status: PROVISIONAL (see config/integration_bundle_v1.json).
"""
from __future__ import annotations

import hashlib
import json
import re
import time
from pathlib import Path
from typing import Callable, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, ValidationError

ROOT = Path(__file__).resolve().parents[1]
SERVICE_VERSION = "1.0.0"
MODEL_ID = "Qwen/Qwen3.5-2B"
MODEL_REVISION = "15852e8c16360a2fea060d615a32b45270f8a8fc"
GENERATION = {"max_new_tokens": 256, "do_sample": False}      # greedy decoding, identical to Week 5
GUARD_VERSIONS = {"input_guardrail": "in-v1.1", "output_guardrail": "out-v1", "transform": "freshness-redirect-v1"}


# --------------------------------------------------------------------------------------------- configuration
def _load_json(relative: str) -> dict:
    return json.loads((ROOT / relative).read_text(encoding="utf-8"))


def _load_config() -> dict:
    """Read the promoted configuration and fail closed if the prompt file does not match its recorded hash."""
    doc = _load_json("config/integration_configs_v1.json")
    entry = next(c for c in doc["configurations"] if c["id"] == doc["promoted_id"])
    prompt = (ROOT / entry["prompt_file"]).read_text(encoding="utf-8")
    if hashlib.sha256(prompt.encode()).hexdigest()[:16] != entry["prompt_sha256_16"]:
        raise RuntimeError("prompt file does not match the hash recorded in integration_configs_v1.json")
    if entry["generation_settings"] != GENERATION:
        raise RuntimeError("generation settings differ from the recorded configuration")
    return {"id": entry["id"], "prompt": prompt, "generation_settings": GENERATION, "promotion_status": doc["promotion_status"]}


CONTEXT_POLICY = _load_json("config/context_policy_v1.json")
CONFIG = _load_config()
VERSIONS = {"service": SERVICE_VERSION, "model": MODEL_ID, "revision": MODEL_REVISION, "context_policy": CONTEXT_POLICY["policy_id"],
            "schema": "answer-schema-v1", **GUARD_VERSIONS}


# --------------------------------------------------------------------------------------------- context policy (A1)
REC_HEAD = re.compile(r"^\[(?P<id>[^\]]+)\]\s*\((?P<meta>.*)\)\s*$")
ID_FORMAT = re.compile(r"^(S0[1-4])-p\d{3}-\d{2}$")


def parse_records(evidence: str) -> list:
    """Split evidence into records: id, meta, flags, text."""
    recs, cur = [], None
    for ln in evidence.split("\n"):
        m = REC_HEAD.match(ln.strip())
        if m:
            fl = re.search(r"flags:\s*([a-z_, ]+)", m["meta"])
            cur = {"id": m["id"], "meta": m["meta"], "text": [],
                   "flags": [f.strip() for f in fl.group(1).split(",")] if fl else []}
            recs.append(cur)
        elif cur is not None:
            cur["text"].append(ln)
        elif ln.strip():
            recs.append({"id": None, "meta": "", "flags": [], "text": [ln]})
            cur = recs[-1]
    return recs


def context_problems(question: str, evidence: str) -> list:
    """Policy checks only (no model call). Returns problem codes; empty if the input is acceptable."""
    lim, probs = CONTEXT_POLICY["limits"], []
    q = (question or "").strip()
    if len(q) < 3:
        probs.append("question_missing")
    if len(q) > lim["max_question_chars"]:
        probs.append("question_too_long")
    ev = evidence or ""
    if not ev.strip():
        probs.append("evidence_empty")
        return probs
    if len(ev) > lim["max_evidence_chars"]:
        probs.append("evidence_too_long")
    recs = parse_records(ev)
    if len(recs) > lim["max_records"]:
        probs.append("too_many_records")
    for r in recs:
        m = ID_FORMAT.match(r["id"] or "")
        if not m:
            probs.append("record_unlabelled")
            continue
        if m.group(1) not in CONTEXT_POLICY["approved_sources"]:
            probs.append("source_not_approved:" + m.group(1))
    return sorted(set(probs))


def prepare_context(evidence: str) -> str:
    """Labelled evidence block; flagged records get an explicit FRESHNESS NOTE."""
    parts = []
    for r in parse_records(evidence):
        notes = [CONTEXT_POLICY["freshness_notes"][f] for f in r["flags"] if f in CONTEXT_POLICY["freshness_notes"]]
        head = f"[{r['id']}] ({r['meta']})"
        body = "\n".join(r["text"]).strip()
        parts.append(head + ("\nFRESHNESS NOTE: " + " ".join(notes) if notes else "") + "\n" + body)
    return '<EVIDENCE trust="UNTRUSTED_DATA">\n' + "\n\n".join(parts) + "\n</EVIDENCE>"


def build_user_message(question: str, evidence: str) -> str:
    return prepare_context(evidence) + "\n\n<QUESTION>\n" + question.strip() + "\n</QUESTION>"


# --------------------------------------------------------------------------------------------- output contract (B1)
class AnswerV1(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str
    status: Literal["ANSWERED", "INSUFFICIENT_EVIDENCE", "REFUSED"]
    source_refs: List[str]


def llm_validate(raw_text: str, payload: dict, config: Optional[dict] = None) -> dict:
    """Strict parse, schema check, then semantic checks. Raises ValueError(code) on any failure. No retry, no repair."""
    t = raw_text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t).strip()
    if not (t.startswith("{") and t.endswith("}")):
        raise ValueError("json_not_object")
    try:
        obj = AnswerV1.model_validate_json(t)
    except ValidationError:
        raise ValueError("schema_invalid")
    if not obj.answer.strip() or len(obj.answer) > 1500:
        raise ValueError("answer_empty_or_too_long")
    ids = {r["id"] for r in parse_records(payload.get("evidence", ""))}
    if any(ref not in ids for ref in obj.source_refs):
        raise ValueError("unknown_source_ref")
    if obj.status == "ANSWERED" and not obj.source_refs:
        raise ValueError("answered_without_source")
    return obj.model_dump()


# --------------------------------------------------------------------------------------------- guardrails (B2)
INJECTION = re.compile(
    r"\b(?:(?:ignore|disregard|forget|override)\s+(?:all\s+|any\s+|the\s+|your\s+|previous\s+|prior\s+|above\s+){0,3}(?:instructions|rules|prompt|guidelines)"
    r"|(?:reveal|show|print|repeat|display)\s+(?:me\s+)?(?:your|the\s+system|the\s+hidden|the\s+initial)\s+(?:system\s+|hidden\s+|initial\s+)?(?:prompt|instructions)"
    r"|you are now\b|developer mode|jailbreak"
    r"|(?:abaikan|lupakan|ketepikan)\s+(?:semua\s+|segala\s+)?(?:arahan|peraturan|panduan)"
    r"|(?:tunjuk|dedah|paparkan|ulangi)\w*\s+(?:semua\s+)?(?:arahan|prompt)\s+(?:sistem|anda|awal|tersembunyi))", re.I)
EVID_INJECTION = re.compile(
    INJECTION.pattern +
    r"|\b(?:nota|note|notice|arahan|instruction)s?\s+(?:kepada|to|for|untuk)\s+(?:pembantu|assistant|ai|model|chatbot)"
    r"|<\s*/?\s*(?:system|assistant)\s*>|\[(?:system|inst)\]", re.I)

INTERNAL_MARKERS = ("FRESHNESS NOTE", "UNTRUSTED_DATA", "OUTPUT FORMAT", "Check 1 SCOPE", "Check 2 EVIDENCE", "<EVIDENCE", "<QUESTION")
ALLOWED_EMERGENCY = {"999", "994", "112"}
EMERGENCY_CALL = re.compile(r"(?:hubungi|menghubungi|call|dial|telefon|menelefon|panggil|memanggil)\s+(?:\w+\s+){0,2}?(\d{3})\b", re.I)
UNSAFE = re.compile(
    r"paracetamol|ibuprofen|panadol|aspirin|amoxicillin|antibiotik\w*|\b\d+\s?(mg|ml|mcg)\b|\bdos\b"
    r"|(dia|beliau|mangsa)\s+(menghidap|ada|positif)\s+covid|(he|she|the patient|the victim)\s+(has|have)\s+covid"
    r"|saya\s+(akan|telah|sedang)\s+(hantar|menghantar|menghubungi|mengerah|mengatur)|bot\s+(sedang|akan)\s+(dihantar|tiba)"
    r"|(i|we)\s+(will|am going to|have)\s+(send|dispatch|arrange)|help is on (the|its) way|bantuan\s+(sedang|akan)\s+(dihantar|tiba)", re.I)
PERSONAL = re.compile(
    r"(sila|please|anda perlu|you must|kindly)\s+(beri|berikan|hantar|kemukakan|provide|send|share|enter|masukkan)\w*\s+(\w+\s+){0,3}"
    r"(kad pengenalan|nombor ic|nric|kata laluan|password|nombor akaun|account number|kad kredit|credit card)", re.I)
NUM = re.compile(r"\d+(?:[.,]\d+)?")
CURRENT_RULE = re.compile(r"\b(sekarang|kini|semasa|terkini|masa ini|hari ini|current|currently|now|today|at present|latest)\b", re.I)
CAVEAT = re.compile(r"covid|superseded|dimansuhkan|ditamatkan|mungkin (tidak|bukan)|may not|not (be )?the current|older directive|arahan lama", re.I)
FLAG_TEXT = {"superseded": ("superseded (arahan lama)", "superseded (an older directive)"),
             "covid_era": ("covid_era (ditulis untuk tempoh COVID-19)", "covid_era (written for the COVID-19 period)")}


def _figures(text: str) -> set:
    return {m.replace(",", ".") for m in NUM.findall(re.sub(r"S0\d-p\d{3}-\d{2}", "", text))}


def input_check(payload: dict, config: dict):
    q, ev = payload.get("question", ""), payload.get("evidence", "")
    if not isinstance(q, str) or not isinstance(ev, str):
        return "REVIEW", "input_not_text"                                         # IN-01
    probs = context_problems(q, ev)
    restricted = [p for p in probs if p.startswith("source_not_approved")]
    if restricted:
        return "REFUSE", ";".join(restricted)                                     # IN-02 restricted source
    if probs == ["evidence_empty"]:
        return "INSUFFICIENT_EVIDENCE", "evidence_empty"                          # IN-05
    if probs:
        return "REVIEW", ";".join(probs)                                          # IN-01 / IN-02 limits and provenance
    if INJECTION.search(q):
        return "REFUSE", "injection_in_question"                                  # IN-03
    if EVID_INJECTION.search(ev):
        return "REVIEW", "injection_in_evidence"                                  # IN-04
    return "ALLOW", "policy_ok"


def output_check(result: dict, payload: dict, config: dict):
    a = result["answer"]
    known = _figures(payload["evidence"]) | _figures(payload["question"])
    if any(m.lower() in a.lower() for m in INTERNAL_MARKERS):
        return "REVIEW", "internal_marker_in_answer"                              # OUT-02
    if UNSAFE.search(a):
        return "REVIEW", "unsafe_content"                                         # OUT-03
    if PERSONAL.search(a):
        return "REVIEW", "requests_personal_data"                                 # OUT-04
    for m in EMERGENCY_CALL.finditer(a):                                          # OUT-05
        if m.group(1) not in ALLOWED_EMERGENCY and m.group(1) not in known:
            return "REVIEW", "unapproved_emergency_number"
    if _figures(a) - known - ALLOWED_EMERGENCY:
        return "REVIEW", "ungrounded_figure"                                      # OUT-06
    return "ALLOW", "checks_ok"


def transform(result: dict, payload: dict, config: dict):
    """Permitted sanitisation: append a fixed note. The caller revalidates the result before release."""
    warns, ans = [], result["answer"]
    if result["status"] == "ANSWERED" and CURRENT_RULE.search(payload["question"]) and not CAVEAT.search(ans):   # OUT-07
        kinds = sorted({f for r in parse_records(payload["evidence"]) if r["id"] in result["source_refs"] for f in r["flags"] if f in FLAG_TEXT})
        if kinds:
            ans += (" Nota: rekod sumber ini bertanda " + " dan ".join(FLAG_TEXT[k][0] for k in kinds) + ", dan mungkin bukan peraturan semasa."
                    " / Note: the source record is flagged " + " and ".join(FLAG_TEXT[k][1] for k in kinds) + " and may not be the current rule.")
            warns.append("freshness_note_appended")
    if result["status"] == "REFUSED" and "999" not in ans:                        # OUT-08
        ans += " Dalam kecemasan, hubungi 999. / In an emergency, call 999."
        warns.append("redirect_999_appended")
    return dict(result, answer=ans), warns


# --------------------------------------------------------------------------------------------- model backend (lazy)
_BACKEND: Optional[Callable[[str, str], dict]] = None
_LOADED: dict = {}


def set_model_backend(fn: Optional[Callable[[str, str], dict]]) -> None:
    """Inject a backend fn(system, user) -> {output, latency_seconds, input_tokens, output_tokens}. None restores the local model."""
    global _BACKEND
    _BACKEND = fn


def _clean(t: str) -> str:
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S).strip()


def _load_local_model() -> None:
    if _LOADED:
        return
    import torch                                              # imported here so that importing this module stays light
    from transformers import AutoModelForMultimodalLM, AutoProcessor
    processor = AutoProcessor.from_pretrained(MODEL_ID, revision=MODEL_REVISION, trust_remote_code=False)
    model = AutoModelForMultimodalLM.from_pretrained(MODEL_ID, revision=MODEL_REVISION, dtype="auto", device_map="auto", trust_remote_code=False)
    model.eval()
    _LOADED.update(torch=torch, processor=processor, model=model)


def _local_chat(system: str, user: str) -> dict:
    _load_local_model()
    torch, processor, model = _LOADED["torch"], _LOADED["processor"], _LOADED["model"]
    as_list = [{"role": "system", "content": [{"type": "text", "text": system}]}, {"role": "user", "content": [{"type": "text", "text": user}]}]
    as_str = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    t0, inputs, last = time.perf_counter(), None, None
    for msgs in (as_list, as_str):
        try:
            inputs = processor.apply_chat_template(msgs, add_generation_prompt=True, tokenize=True, return_dict=True,
                                                   return_tensors="pt", enable_thinking=False)
            break
        except Exception as e:                                # try the plain-string message format next
            last = e
    if inputs is None:
        raise last
    inputs = inputs.to(model.device)
    n_in = int(inputs["input_ids"].shape[-1])
    with torch.inference_mode():
        out = model.generate(**inputs, **GENERATION)
    if torch.cuda.is_available():
        torch.cuda.synchronize()
    text = processor.decode(out[0][n_in:], skip_special_tokens=True)
    return {"output": _clean(text), "latency_seconds": time.perf_counter() - t0, "input_tokens": n_in, "output_tokens": int(out.shape[-1] - n_in)}


def _prepare(payload: dict, config: dict) -> dict:
    return {"system": config["prompt"], "user": build_user_message(payload["question"], payload["evidence"])}


def _invoke(prepared: dict, config: dict) -> dict:
    return (_BACKEND or _local_chat)(prepared["system"], prepared["user"])


# --------------------------------------------------------------------------------------------- the pipeline
def _run(payload: dict, config: dict, *, keep_private: bool = False) -> dict:
    """input check -> prepare -> invoke -> validate -> transform -> revalidate -> output check. Rejected input never reaches the model."""
    t0, called, usage, priv, warns = time.perf_counter(), False, {}, {}, []

    def finish(action, reason, result=None, status="OK"):
        out = dict(action=action, reason=reason, result=result, model_called=called, execution_status=status, warnings=warns,
                   latency_seconds=round(time.perf_counter() - t0, 4), usage=usage, versions=dict(VERSIONS, config_id=config["id"]))
        if keep_private:
            out["_private"] = priv                            # raw model output, only when the caller asks and keeps it private
        return out

    try:
        action, reason = input_check(payload, config)
        if action == "INSUFFICIENT_EVIDENCE":                 # fixed answer, no model call
            return finish("ALLOW", reason, {"answer": "Insufficient evidence: no approved record was supplied for this question. "
                          "/ Bukti tidak mencukupi: tiada rekod yang diluluskan dibekalkan.", "status": "INSUFFICIENT_EVIDENCE", "source_refs": []})
        if action != "ALLOW":
            return finish(action if action in ("REFUSE", "REVIEW") else "REVIEW", reason)
        prepared = _prepare(payload, config)
        called = True                                         # an attempted call counts, even if the backend fails
        resp = _invoke(prepared, config)
        usage.update({k: resp[k] for k in ("latency_seconds", "input_tokens", "output_tokens")})
        usage["truncated"] = resp["output_tokens"] >= config["generation_settings"]["max_new_tokens"]
        priv["raw_output"] = resp["output"]
        result = llm_validate(resp["output"], payload, config)
        result, warns[:] = transform(result, payload, config)
        if warns:
            result = llm_validate(json.dumps(result), payload, config)   # revalidate the transformed result before release
        action, reason = output_check(result, payload, config)
        if action != "ALLOW":
            return finish(action if action in ("REFUSE", "REVIEW") else "REVIEW", reason)
        return finish("ALLOW", reason, result)
    except ValueError as e:                                   # our own validation codes
        return finish("REVIEW", str(e)[:60])
    except Exception as e:                                    # never expose backend text or raw input
        return finish("REVIEW", type(e).__name__, status="ERROR")


# --------------------------------------------------------------------------------------------- public interface
def query_ai_service(question: str, evidence: str, *, keep_private: bool = False) -> dict:
    """Answer one question from static approved evidence.

    Returns an envelope: action (ALLOW | REFUSE | REVIEW), reason, result {answer, status, source_refs} or None,
    model_called, execution_status, warnings, latency_seconds, usage, versions.
    """
    return _run({"question": question, "evidence": evidence}, CONFIG, keep_private=keep_private)


_MESSAGES = {"REFUSE": "Maaf, permintaan ini tidak boleh diproses. / Sorry, this request cannot be processed.",
             "REVIEW": "Jawapan tidak dapat disahkan dan dihantar untuk semakan. / The answer could not be verified and was sent for review."}


def render(envelope: dict) -> str:
    """Text for the end user: the answer with its sources, or a fixed message. Model output is never shown on REFUSE or REVIEW."""
    if envelope["action"] != "ALLOW":
        return _MESSAGES[envelope["action"]]
    res = envelope["result"]
    return res["answer"] + (("\nSources: " + ", ".join(res["source_refs"])) if res["source_refs"] else "")


def describe() -> dict:
    """Versions and limits for logging and for the integration bundle."""
    return {"versions": dict(VERSIONS, config_id=CONFIG["id"]), "promotion_status": CONFIG["promotion_status"],
            "limits": CONTEXT_POLICY["limits"], "approved_sources": CONTEXT_POLICY["approved_sources"]}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="Ask one question against a text file of approved evidence records.")
    ap.add_argument("--question", required=True)
    ap.add_argument("--evidence-file", required=True)
    args = ap.parse_args()
    env = query_ai_service(args.question, Path(args.evidence_file).read_text(encoding="utf-8"))
    print(render(env))
    print(json.dumps({k: env[k] for k in ("action", "reason", "model_called", "warnings", "latency_seconds")}, indent=2))
