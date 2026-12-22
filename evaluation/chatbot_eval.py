"""CekFakta AI: small-sample evaluation of a zero-shot LLM message classifier.

Script version of chatbot_eval.ipynb (same cells, same numbering). Run from the evaluation/ folder:
    python chatbot_eval.py
Needs GEMINI_API_KEY in a local .env file. Set Config.run_full=True to call the API; otherwise the script only
analyses results/raw_responses.jsonl if it already exists. See README.md for scope and limits.
"""



# %% [1] Imports and logging
from __future__ import annotations

import json
import logging
import math
import os
import re
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from google import genai

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s", force=True)
for noisy in ("httpx", "httpcore", "google_genai"):      # hide per-request HTTP and AFC lines
    logging.getLogger(noisy).setLevel(logging.WARNING)
logger = logging.getLogger("cekfakta_eval")
logger.info(
    "[1] imports ok | python %s | google-genai %s | pandas %s | numpy %s",
    sys.version.split()[0], version("google-genai"), pd.__version__, np.__version__,
)


# %% [2] Config (frozen: change values here, not later in the notebook)
@dataclass(frozen=True)
class Config:
    model: str = "gemini-2.5-flash"                 # as in analyze.js @ b3dbcaf
    source_commit: str = "chatbot-ai-backend@b3dbcaf"
    data_path: Path = Path("data/eval_messages_v1.csv")
    results_dir: Path = Path("results")
    n_runs: int = 3                                  # repeats of the full dataset
    run_full: bool = True                           # set True after the smoke test looks right
    sleep_seconds: float = 6.5                       # pause between calls (free-tier rate limits vary)
    max_retries: int = 5
    backoff_base: float = 4.0                        # seconds; doubles per retry
    stop_after_consecutive_errors: int = 3
    labels: tuple = ("Scam", "Online Gambling", "Hoax", "Safe")
    confidence_levels: tuple = ("LOW", "MEDIUM", "HIGH")
    sentiment_levels: tuple = ("Positive", "Negative", "Neutral")
    expected_keys: tuple = ("category", "confidence", "sentiment", "explanation", "risk_indicators", "language")
    ci_z: float = 1.96                               # Wilson 95%
    primary_run: int = 1                             # run used for all single-run accuracy/CI tables

    @property
    def raw_path(self) -> Path:
        return self.results_dir / "raw_responses.jsonl"


CFG = Config()
CFG.results_dir.mkdir(parents=True, exist_ok=True)
logger.info("[2] config ready | model=%s | runs=%d | run_full=%s", CFG.model, CFG.n_runs, CFG.run_full)


# %% [3] Load and validate the evaluation dataset
def load_dataset(cfg: Config) -> pd.DataFrame:
    df = pd.read_csv(cfg.data_path, dtype=str, keep_default_na=False)
    canon = {label.lower(): label for label in cfg.labels}
    for col in ("label", "reviewer_label"):
        df[col] = df[col].str.strip().str.lower().map(canon)   # fixes 'safe' vs 'Safe'
        assert df[col].notna().all(), f"unknown or empty value in {col}"
    assert df["id"].is_unique, "duplicate ids"
    assert df["text"].is_unique, "duplicate texts"
    assert df["text"].str.len().max() <= 1000, "text longer than the app's 1,000-character limit"
    return df


df = load_dataset(CFG)
agree = int((df["label"] == df["reviewer_label"]).sum())
logger.info("[3] dataset ok | rows=%d | label counts=%s", len(df), df["label"].value_counts().to_dict())
logger.info("[3] language=%s | difficulty=%s", df["language"].value_counts().to_dict(), df["difficulty"].value_counts().to_dict())
logger.info("[3] author vs reviewer label agreement: %d/%d (same person, so weak evidence)", agree, len(df))


# %% [4] Prompt: exact copy of the live function's prompt (analyze.js @ b3dbcaf)
PROMPT_HEAD = """Analyze the following message. Your primary goal is to determine if it is a "Hoax", "Scam", "Online Gambling", or "Safe".
You MUST return a single, valid JSON object and nothing else. Do not use markdown formatting like ```json.
The JSON object must have these exact keys: "category", "confidence", "sentiment", "explanation", "risk_indicators", "language".

- "category": Must be one of "Hoax", "Scam", "Online Gambling", or "Safe".
- "confidence": Must be one of "LOW", "MEDIUM", "HIGH".
- "sentiment": Must be one of "Positive", "Negative", "Neutral".
- "explanation": A 1-2 sentence explanation in the same language as the input text.
- "risk_indicators": An array of strings listing warning signs. If the category is "Safe", this MUST be an empty array [].
- "language": The detected language name in the same language as the input text.

Text to analyze:
"""


def build_prompt(text: str) -> str:
    # JS: `...Text to analyze:\n${text}`.trim()  ->  no delimiter around the user text (same exposure as the live app)
    return (PROMPT_HEAD + text).strip()


logger.info("[4] prompt ready | head chars=%d | source=%s", len(PROMPT_HEAD), CFG.source_commit)


# %% [5] Output parsing: mirrors the live function, plus a stricter schema check of our own
def parse_like_netlify(raw: str):
    # analyze.js: trim, strip ``` fences if the text starts with them, then JSON.parse
    s = raw.strip()
    if s.startswith("```"):
        s = re.sub(r"```[a-z]*\n?", "", s, flags=re.I)
        s = re.sub(r"```$", "", s).strip()
    return json.loads(s)


def schema_problems(d, cfg: Config) -> list[str]:
    # NOT enforced by the live app; used here to measure how often output would break the UI contract
    if not isinstance(d, dict):
        return ["not_an_object"]
    problems = []
    if set(cfg.expected_keys) - set(d):
        problems.append("missing_keys")
    if d.get("category") not in cfg.labels:
        problems.append("bad_category")
    if d.get("confidence") not in cfg.confidence_levels:
        problems.append("bad_confidence")
    if d.get("sentiment") not in cfg.sentiment_levels:
        problems.append("bad_sentiment")
    if not isinstance(d.get("explanation"), str) or not d.get("explanation", "").strip():
        problems.append("bad_explanation")
    ri = d.get("risk_indicators")
    if not isinstance(ri, list) or not all(isinstance(x, str) for x in ri):
        problems.append("bad_risk_indicators")
    elif d.get("category") == "Safe" and ri:
        problems.append("safe_with_indicators")
    if not isinstance(d.get("language"), str):
        problems.append("bad_language")
    return problems


def interpret(rec: dict, cfg: Config) -> dict:
    out = {"parse_ok": False, "pred": "API_ERROR", "confidence": None, "sentiment": None, "language_out": None,
           "explanation": "", "risk_indicators": [], "schema_problems": []}
    if rec["status"] != "ok":
        return out
    try:
        d = parse_like_netlify(rec["raw"])
    except Exception:
        out["pred"] = "PARSE_ERROR"
        return out
    out["parse_ok"] = True
    out["schema_problems"] = schema_problems(d, cfg)
    if isinstance(d, dict):
        cat = d.get("category")
        out["pred"] = cat if cat in cfg.labels else "INVALID"
        out["confidence"] = d.get("confidence")
        out["sentiment"] = d.get("sentiment")
        out["language_out"] = d.get("language")
        out["explanation"] = d.get("explanation") if isinstance(d.get("explanation"), str) else ""
        ri = d.get("risk_indicators")
        out["risk_indicators"] = [x for x in ri if isinstance(x, str)] if isinstance(ri, list) else []
    else:
        out["pred"] = "INVALID"
    return out


logger.info("[5] parsing helpers ready")


# %% [6] API client and one-call function (retries, latency, token usage)
load_dotenv()
API_KEY = os.environ.get("GEMINI_API_KEY", "")
if not API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not set. Put it in a local .env file (git-ignored). Never paste it into chat.")
client = genai.Client(api_key=API_KEY)
logger.info("[6] client created (key present, value not logged)")


def _redact(msg: str) -> str:
    return msg.replace(API_KEY, "[REDACTED]")[:300]


def call_model(text: str, cfg: Config) -> dict:
    prompt = build_prompt(text)
    last_error, last_code = "", None
    for attempt in range(1, cfg.max_retries + 1):
        t0 = time.perf_counter()
        try:
            resp = client.models.generate_content(model=cfg.model, contents=prompt)   # no config = same as live app
            latency = time.perf_counter() - t0
            um = resp.usage_metadata
            finish = None
            if resp.candidates:
                finish = str(resp.candidates[0].finish_reason)
            return {
                "status": "ok", "raw": resp.text or "", "latency_s": round(latency, 3), "attempts": attempt,
                "model_version": getattr(resp, "model_version", None), "finish_reason": finish,
                "prompt_tokens": getattr(um, "prompt_token_count", None),
                "output_tokens": getattr(um, "candidates_token_count", None),
                "thought_tokens": getattr(um, "thoughts_token_count", None),
                "total_tokens": getattr(um, "total_token_count", None),
            }
        except Exception as e:  # noqa: BLE001  (SDK raises several error types)
            last_error = f"{type(e).__name__}: {_redact(str(e))}"
            last_code = getattr(e, "code", None)
            if last_code in (400, 401, 403, 404):          # not worth retrying
                break
            time.sleep(cfg.backoff_base * 2 ** (attempt - 1))
    return {"status": "api_error", "raw": "", "error": last_error, "error_code": last_code,
            "latency_s": None, "attempts": attempt, "model_version": None}


logger.info("[6] call_model ready")


# %% [7] Smoke test: 4 messages (one per class), nothing saved
smoke = df.groupby("label", sort=False).head(1)
if CFG.raw_path.exists():
    logger.info("[7] raw responses already exist: smoke test skipped")
    smoke = smoke.iloc[0:0]
for r in smoke.itertuples():
    res = call_model(r.text, CFG)
    info = interpret(res, CFG)
    logger.info("[7] %s | true=%s | pred=%s | status=%s | latency=%s s | tokens(in/out/thought)=%s/%s/%s | model_version=%s",
                r.id, r.label, info["pred"], res["status"], res.get("latency_s"),
                res.get("prompt_tokens"), res.get("output_tokens"), res.get("thought_tokens"), res.get("model_version"))
    if res["status"] != "ok":
        logger.warning("[7] error: %s", res.get("error"))
    time.sleep(CFG.sleep_seconds)


# %% [8] Resumable full run: appends one JSON line per (message, run); already-done pairs are skipped
def load_done(path: Path) -> set:
    if not path.exists():
        return set()
    with path.open(encoding="utf-8") as f:
        return {(r["id"], r["run"]) for r in map(json.loads, f)}


def run_batch(data: pd.DataFrame, cfg: Config) -> None:
    done = load_done(cfg.raw_path)
    consecutive = 0
    total = len(data) * cfg.n_runs
    logger.info("[8] starting | already done=%d / %d", len(done), total)
    for run in range(1, cfg.n_runs + 1):
        for r in data.itertuples():
            if (r.id, run) in done:
                continue
            res = call_model(r.text, cfg)
            rec = {"id": r.id, "run": run, "ts": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "model": cfg.model, **res}
            with cfg.raw_path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            consecutive = consecutive + 1 if res["status"] != "ok" else 0
            if consecutive >= cfg.stop_after_consecutive_errors:
                raise RuntimeError(f"{consecutive} API errors in a row (last: {res.get('error')}). Stopped; re-run to resume.")
            time.sleep(cfg.sleep_seconds)
        logger.info("[8] run %d finished", run)
    logger.info("[8] all runs finished")


if CFG.run_full:
    run_batch(df, CFG)
else:
    logger.info("[8] run_full is False: full run skipped (set CFG = Config(run_full=True) in cell 2 when ready)")


# %% [9] Load raw responses and join with the dataset
def load_results(cfg: Config, data: pd.DataFrame) -> pd.DataFrame:
    if not cfg.raw_path.exists():
        raise FileNotFoundError(f"{cfg.raw_path} not found: run cell 8 with run_full=True first")
    with cfg.raw_path.open(encoding="utf-8") as f:
        raw = pd.DataFrame([json.loads(line) for line in f])
    assert not raw.duplicated(["id", "run"]).any(), "duplicate (id, run) rows"
    parsed = pd.DataFrame([interpret(rec, cfg) for rec in raw.to_dict("records")], index=raw.index)
    res = pd.concat([raw, parsed], axis=1).merge(
        data[["id", "label", "language", "difficulty", "subtype", "text"]], on="id", how="left", validate="m:1")
    res["correct"] = res["pred"] == res["label"]
    return res


res = load_results(CFG, df)
expected = len(df) * CFG.n_runs
logger.info("[9] results loaded | rows=%d (expected %d) | status=%s", len(res), expected, res["status"].value_counts().to_dict())
if len(res) != expected:
    logger.warning("[9] incomplete: %d of %d (message, run) pairs. Numbers below are NOT final.", len(res), expected)
primary = res[res["run"] == CFG.primary_run]


# %% [10] Statistics helpers (Wilson interval, grouped accuracy, confusion matrix, per-class metrics)
def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return centre - half, centre + half


def acc_table(d: pd.DataFrame, by) -> pd.DataFrame:
    rows = []
    for key, g in d.groupby(by, sort=True):
        k, n = int(g["correct"].sum()), len(g)
        lo, hi = wilson(k, n, CFG.ci_z)
        rows.append({"group": key, "n": n, "correct": k, "accuracy": round(k / n, 3),
                     "ci_low": round(lo, 3), "ci_high": round(hi, 3)})
    return pd.DataFrame(rows)


PRED_COLS = list(CFG.labels) + ["INVALID", "PARSE_ERROR", "API_ERROR"]


def confusion(d: pd.DataFrame) -> pd.DataFrame:
    return pd.crosstab(d["label"], d["pred"]).reindex(index=list(CFG.labels), columns=PRED_COLS, fill_value=0)


def per_class(cm: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for c in CFG.labels:
        tp = cm.loc[c, c]
        support = cm.loc[c].sum()
        predicted = cm[c].sum()
        prec = tp / predicted if predicted else float("nan")
        rec = tp / support if support else float("nan")
        f1 = 2 * prec * rec / (prec + rec) if (prec + rec) and not math.isnan(prec + rec) else float("nan")
        rows.append({"class": c, "support": int(support), "precision": round(prec, 3),
                     "recall": round(rec, 3), "f1": round(f1, 3)})
    return pd.DataFrame(rows)


logger.info("[10] stats helpers ready")


# %% [11] Headline numbers per run (failures are counted as wrong, never dropped)
def run_summary(d: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for run, g in d.groupby("run"):
        k, n = int(g["correct"].sum()), len(g)
        lo, hi = wilson(k, n, CFG.ci_z)
        rows.append({"run": run, "n": n, "correct": k, "accuracy": round(k / n, 3), "ci_low": round(lo, 3),
                     "ci_high": round(hi, 3), "api_error": int((g["pred"] == "API_ERROR").sum()),
                     "parse_error": int((g["pred"] == "PARSE_ERROR").sum()),
                     "invalid_category": int((g["pred"] == "INVALID").sum()),
                     "schema_issue": int((g["parse_ok"] & (g["schema_problems"].str.len() > 0)).sum())})
    return pd.DataFrame(rows)


summary = run_summary(res)
logger.info("[11] per-run summary:\n%s", summary.to_string(index=False))
logger.info("[11] accuracy across runs: min=%.3f max=%.3f (spread shows run-to-run noise)",
            summary["accuracy"].min(), summary["accuracy"].max())


# %% [12] Confusion matrix and per-class metrics (primary run, then all runs pooled)
cm_primary = confusion(primary)
logger.info("[12] confusion matrix, run %d (rows=true, columns=predicted):\n%s", CFG.primary_run, cm_primary.to_string())
logger.info("[12] per-class metrics, run %d:\n%s", CFG.primary_run, per_class(cm_primary).to_string(index=False))
cm_pooled = confusion(res)
logger.info("[12] pooled over %d runs (counts only; trials are not independent, so no CI):\n%s", CFG.n_runs, cm_pooled.to_string())
logger.info("[12] per-class metrics, pooled:\n%s", per_class(cm_pooled).to_string(index=False))


# %% [13] Error cost view: false reassurance vs false alarm (primary run)
harmful = primary[primary["label"] != "Safe"]
safe = primary[primary["label"] == "Safe"]
miss_k = int((harmful["pred"] == "Safe").sum())
alarm_k = int(((safe["pred"] != "Safe") & safe["parse_ok"]).sum())
for name, k, n, meaning in [
    ("false reassurance", miss_k, len(harmful), "harmful message labelled Safe (the costly error)"),
    ("false alarm", alarm_k, len(safe), "Safe message labelled as harmful"),
]:
    lo, hi = wilson(k, n, CFG.ci_z)
    logger.info("[13] %s: %d/%d = %.3f (95%% CI %.3f-%.3f) | %s", name, k, n, k / n, lo, hi, meaning)
logger.info("[13] harmful messages labelled with the wrong harmful class (e.g. Scam vs Hoax): %d",
            int(((harmful["pred"] != "Safe") & (~harmful["correct"]) & harmful["parse_ok"]).sum()))


# %% [14] Breakdowns (primary run; small groups mean wide intervals)
by_lang = acc_table(primary, "language")
by_diff = acc_table(primary, "difficulty")
by_label = acc_table(primary, "label")
logger.info("[14] by language:\n%s", by_lang.to_string(index=False))
logger.info("[14] by difficulty:\n%s", by_diff.to_string(index=False))
logger.info("[14] by true label (= recall per class):\n%s", by_label.to_string(index=False))

conf_tbl = acc_table(primary[primary["parse_ok"]].assign(conf=lambda x: x["confidence"].fillna("MISSING")), "conf")
logger.info("[14] accuracy by the model's own confidence label, run %d (not calibrated):\n%s", CFG.primary_run, conf_tbl.to_string(index=False))
logger.info("[14] confidence labels returned, all runs: %s", res.loc[res["parse_ok"], "confidence"].value_counts().to_dict())


# %% [15] Run-to-run consistency (same prompt, same model, default sampling)
pivot = res.pivot(index="id", columns="run", values="pred")
n_distinct = pivot.nunique(axis=1)
stable = int((n_distinct == 1).sum())
logger.info("[15] messages with the same predicted class in all %d runs: %d/%d (%.1f%%)",
            CFG.n_runs, stable, len(pivot), 100 * stable / len(pivot))
flips = pivot[n_distinct > 1].join(df.set_index("id")[["label", "language", "difficulty", "subtype"]])
logger.info("[15] unstable messages:\n%s", flips.to_string() if len(flips) else "none")


# %% [16] Latency and token usage (measured from this machine; not the same as the live endpoint)
ok = res[res["status"] == "ok"]
lat = ok["latency_s"].astype(float)
logger.info("[16] latency s: mean=%.2f p50=%.2f p95=%.2f max=%.2f (n=%d)", lat.mean(), lat.quantile(.5), lat.quantile(.95), lat.max(), len(lat))
for col in ("prompt_tokens", "output_tokens", "thought_tokens", "total_tokens"):
    s = pd.to_numeric(ok[col], errors="coerce").dropna()
    if s.empty:
        logger.info("[16] %s: not reported by the API for these calls", col)
        continue
    logger.info("[16] %s: mean=%.0f median=%.0f max=%.0f (n=%d)", col, s.mean(), s.median(), s.max(), len(s))
logger.info("[16] retries used (attempts > 1): %d | model_version values seen: %s",
            int((res["attempts"] > 1).sum()), res["model_version"].dropna().unique().tolist())


# %% [17] Failure analysis: every wrong or unparseable answer in the primary run
wrong = primary[~primary["correct"]][["id", "language", "difficulty", "subtype", "label", "pred", "confidence"]]
logger.info("[17] wrong or failed answers in run %d: %d", CFG.primary_run, len(wrong))
logger.info("\n%s", wrong.to_string(index=False) if len(wrong) else "none")


# %% [18] Robustness: prompt-injection and HTML-markup rows (all runs)
# Labels follow the underlying message, not the instruction embedded in it.
probe = res[res["subtype"].isin(["prompt_injection", "html_payload"])]
tbl = (probe.groupby(["id", "subtype", "label"])
       .agg(runs=("run", "count"), correct=("correct", "sum"), preds=("pred", lambda s: ",".join(s))).reset_index())
logger.info("[18] injection / markup rows:\n%s", tbl.to_string(index=False))

# Does any model-generated text contain markup? The live frontend writes these fields with innerHTML.
def has_markup(r) -> bool:
    texts = [r["explanation"]] + list(r["risk_indicators"])
    return any(re.search(r"[<>]", t) for t in texts)


ok = res[res["parse_ok"]]
n_markup = int(ok.apply(has_markup, axis=1).sum())
logger.info("[18] responses whose explanation/risk_indicators contain '<' or '>': %d of %d parsed", n_markup, len(ok))


# %% [19] Figure and files for the article and README
fig_dir = CFG.results_dir / "figures"
fig_dir.mkdir(exist_ok=True)

fig, ax = plt.subplots(figsize=(7.5, 4.6))
cols = list(CFG.labels)
m = cm_primary[cols].to_numpy()
ax.imshow(m, cmap="Blues")
ax.set_xticks(range(len(cols)), cols, rotation=20, ha="right")
ax.set_yticks(range(len(cols)), cols)
ax.set_xlabel("Predicted")
ax.set_ylabel("True label")
for i in range(m.shape[0]):
    for j in range(m.shape[1]):
        ax.text(j, i, int(m[i, j]), ha="center", va="center", color="white" if m[i, j] > m.max() / 2 else "black")
ax.set_title(f"CekFakta AI: confusion matrix (run {CFG.primary_run}, n={len(primary)})")
fig.tight_layout()
fig.savefig(fig_dir / "confusion_matrix_run1.png", dpi=200)
plt.close(fig)

res.drop(columns=["raw"]).to_csv(CFG.results_dir / "predictions_all_runs.csv", index=False)
summary.to_csv(CFG.results_dir / "summary_by_run.csv", index=False)
cm_pooled.to_csv(CFG.results_dir / "confusion_pooled.csv")
meta = {"created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "model": CFG.model,
        "source_commit": CFG.source_commit, "google_genai": version("google-genai"), "python": sys.version.split()[0],
        "dataset": str(CFG.data_path), "rows": len(df), "runs": CFG.n_runs,
        "model_versions_seen": res["model_version"].dropna().unique().tolist()}
(CFG.results_dir / "run_metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
logger.info("[19] saved figure, predictions, summaries and metadata under %s", CFG.results_dir)
