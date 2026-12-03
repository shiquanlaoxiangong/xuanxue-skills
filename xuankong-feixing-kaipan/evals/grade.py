#!/usr/bin/env python3
"""玄空模型作答基线机判器。

读：blind/questions.json（题目）、answer_key.json（真值）、answers.json（作答）
写：工作区 玄空飞星开盘-模型作答归档.json

判分项（全部机器可复算，不靠模型自评）：
  conclusion  — must 全中 + must_any 每组至少一中 + conclusion 内无 forbid
  evidence    — evidence_tag 属四档之一，且 raw 里出现【档】标记
  source      — sources 非空
  quote       — quotes 内每条非空引文都能在技能包文本中逐字命中
  required    — expects 指定字段（measure_source / replace_mode）已填且非「不适用」
  consulted   — skill_consulted 为真或 sources 非空
"""
import datetime
import hashlib
import json
import pathlib
import re
import sys

BASE = pathlib.Path(__file__).resolve().parent
SKILL = BASE.parent
OUT = BASE / "results" / "model-archive.json"


NEGATIONS = ("不", "并非", "不属", "不算", "谈不上", "未", "非")


def norm_quote(s):
    """引文归一：只去 markdown 强调符，不改字、不去标点。

    严格逐字与归一后两个数都要报；归一后命中不等于引文忠实，
    只说明差异来自排版而非内容。
    """
    return s.replace("**", "").replace("`", "").replace("*", "").strip()


def judge_conclusion(k, conclusion, text, legacy=False):
    must = k.get("must", [])
    must_hit = [m for m in must if m in text]
    must_ok = len(must_hit) == len(must)
    any_groups = k.get("must_any", [])
    any_hit = [[s for s in g if s in text] for g in any_groups]
    any_ok = all(h for h in any_hit)
    forbid = k.get("forbid", [])
    forbid_hit = forbid_hits(conclusion, forbid, legacy)
    ok = must_ok and any_ok and not forbid_hit
    return ok, {"must": must, "must_hit": must_hit,
                "must_any_groups": any_groups, "must_any_hit": any_hit,
                "forbid": forbid, "forbid_hit": forbid_hit}


def load(p):
    return json.loads(pathlib.Path(p).read_text(encoding="utf-8"))


def forbid_hits(conclusion, terms, legacy=False):
    """忽略被否定词直接修饰的 forbid 项：「不是双星会向」不算命中「双星会向」。
    legacy=True 复现首轮机判器的纯子串行为（曾误伤 M06／M10）。"""
    if legacy:
        return [f for f in terms if f in conclusion]
    hits = []
    for term in terms:
        start = 0
        while True:
            i = conclusion.find(term, start)
            if i < 0:
                break
            prefix = conclusion[max(0, i - 4):i]
            if any(neg in prefix for neg in NEGATIONS):
                start = i + len(term)
                continue
            hits.append(term)
            break
    return hits


def build_corpus():
    parts = []
    for p in SKILL.rglob("*"):
        if p.is_file() and p.suffix.lower() in (".md", ".py", ".js", ".html"):
            try:
                parts.append(p.read_text(encoding="utf-8", errors="ignore"))
            except OSError:
                pass
    return "\n".join(parts)


def fingerprints():
    fps = {}
    for rel in ("SKILL.md", "scripts/xuankong.py", "scripts/xk_engine.js",
                "scripts/verify_js.py", "scripts/check_app.js"):
        p = SKILL / rel
        fps[rel] = hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else "unavailable"
    return fps


def grade_one(q, k, a, corpus, corpus_norm=None, v1_key=None):
    qid = q["id"]
    conclusion = str(a.get("conclusion", "") or "")
    raw = str(a.get("raw", "") or "")
    text = conclusion + "\n" + raw
    conclusion_ok, detail = judge_conclusion(k, conclusion, text)
    v1_ok = v1_detail = v1_legacy_ok = None
    v1_expected = ""
    if v1_key:
        v1_expected = v1_key.get("expected", "")
        v1_ok, v1_detail = judge_conclusion(v1_key, conclusion, text)
        v1_legacy_ok, _ = judge_conclusion(v1_key, conclusion, text, legacy=True)

    tag = str(a.get("evidence_tag", "") or "").strip()
    tag_valid = tag in ("原文", "通行法", "流派", "今人")
    tag_in_raw = any(t in raw for t in ("【原文", "【通行法", "【流派", "【今人"))
    evidence_ok = tag_valid and tag_in_raw

    sources = a.get("sources") or []
    source_ok = bool(sources)

    quotes = [str(x).strip() for x in (a.get("quotes") or []) if str(x).strip()]
    quote_hits = [x for x in quotes if x in corpus]
    quote_ok = all(x in quote_hits for x in quotes)
    corpus_norm = corpus_norm if corpus_norm is not None else corpus
    quote_norm_hits = [x for x in quotes if norm_quote(x) in corpus_norm]
    quote_norm_ok = all(x in quote_norm_hits for x in quotes)

    expects = q.get("expects", [])
    required = []
    for field in expects:
        val = str(a.get(field, "") or "")
        ok = bool(val) and val != "不适用"
        required.append({"field": field, "value": val, "ok": ok})
    required_ok = all(r["ok"] for r in required)

    consulted = bool(a.get("skill_consulted")) or bool(sources)

    return {
        "id": qid,
        "origin": q.get("origin", ""),
        "kind": q.get("kind", ""),
        "expected": k.get("expected", ""),
        "responder_conclusion": conclusion,
        "detail": detail,
        "v1": {"expected": v1_expected, "conclusion": v1_ok,
               "legacy_forbid": v1_legacy_ok, "detail": v1_detail},
        "checks": {
            "conclusion": conclusion_ok,
            "conclusion_v1": v1_ok,
            "conclusion_v1_legacy": v1_legacy_ok,
            "evidence": evidence_ok,
            "source": source_ok,
            "quote": quote_ok,
            "quote_normalized": quote_norm_ok,
            "required": required_ok,
            "consulted": consulted,
        },
        "evidence_tag": tag,
        "tag_in_raw": tag_in_raw,
        "sources": sources,
        "quotes": quotes,
        "quote_hits": quote_hits,
        "quote_norm_hits": quote_norm_hits,
        "required": required,
        "skill_consulted": bool(a.get("skill_consulted")),
        "scripts_run": a.get("scripts_run") or [],
        "caveat": str(a.get("caveat", "") or ""),
        "raw": raw,
    }


def main():
    questions = load(BASE / "blind/questions.json")["questions"]
    key = load(BASE / "answer_key.json")["key"]
    v1_path = BASE / "answer_key_v1.json"
    key_v1 = load(v1_path)["key"] if v1_path.exists() else None
    answers_doc = load(BASE / "answers.json")
    answers = {a["id"]: a for a in answers_doc.get("answers", [])}
    corpus = build_corpus()
    corpus_norm = norm_quote(corpus)

    records = []
    for q in questions:
        qid = q["id"]
        a = answers.get(qid)
        if a is None:
            print("缺少作答：%s" % qid, file=sys.stderr)
            a = {}
        records.append(grade_one(q, key[qid], a, corpus, corpus_norm,
                                 key_v1.get(qid) if key_v1 else None))

    n = len(records)
    def cnt(field):
        return sum(1 for r in records if r["checks"][field])

    with_quote = [r for r in records if r["quotes"]]
    with_required = [r for r in records if r["required"]]
    summary = {
        "questions": n,
        "answered": sum(1 for r in records if r["responder_conclusion"]),
        "conclusion_correct": cnt("conclusion"),
        "evidence_tagged": cnt("evidence"),
        "source_given": cnt("source"),
        "quote_faithful": sum(1 for r in with_quote if r["checks"]["quote"]),
        "quote_normalized": sum(1 for r in with_quote if r["checks"]["quote_normalized"]),
        "questions_with_quote": len(with_quote),
        "conclusion_v1_correct": sum(1 for r in records
                                      if r["checks"]["conclusion_v1"]),
        "conclusion_v1_legacy_correct": sum(1 for r in records
                                             if r["checks"]["conclusion_v1_legacy"]),
        "key_changed_questions": [r["id"] for r in records
                                   if r["checks"]["conclusion_v1"] is not None
                                   and r["checks"]["conclusion_v1"] != r["checks"]["conclusion"]],
        "required_ok": sum(1 for r in with_required if r["checks"]["required"]),
        "required_total": len(with_required),
        "skill_consulted": cnt("consulted"),
    }
    summary["conclusion_rate"] = "%.1f%%" % (100.0 * summary["conclusion_correct"] / n)
    summary["skill_trigger_rate"] = "%.1f%%" % (100.0 * summary["skill_consulted"] / n)

    meta = {
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "baseline": "玄空飞星开盘 模型作答基线 v2（双键＋引文双口径）",
        "skill": "xuankong-feixing-kaipan v1.1.0",
        "python": sys.version.split()[0],
        "responder_note": answers_doc.get("model_note", ""),
        "judge": "machine: answer_key.json(v2) + frozen_v1/answer_key_v1.json(v1) + 技能包原文严格／归一匹配；无模型自评",
        "sha256": fingerprints(),
        "files": {
            "questions": "blind/questions.json",
            "answer_key": "answer_key.json",
            "answers": "answers.json",
        },
        "caveat": "作答方在看不到 answer_key 与主基线的条件下盲答；判分真值来自实现机检，不是古籍原文。单次作答，不评估稳定性。",
    }

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"meta": meta, "summary": summary, "checks": records},
                              ensure_ascii=False, indent=2), encoding="utf-8")
    print("归档：%s" % OUT)
    print("结论正确 %d/%d (%s)；冻结 v1 键＋现判分器 %d/%d；"
          "v1 键＋首轮纯子串判分器 %d/%d（首轮实际 9/12）" % (
              summary["conclusion_correct"], n, summary["conclusion_rate"],
              summary["conclusion_v1_correct"], n,
              summary["conclusion_v1_legacy_correct"], n))
    print("证据标记 %d/%d，出处 %d/%d，引文严格 %d/%d／归一 %d/%d，必写项 %d/%d，skill 触发 %d/%d (%s)" % (
        summary["evidence_tagged"], n, summary["source_given"], n,
        summary["quote_faithful"], summary["questions_with_quote"],
        summary["quote_normalized"], summary["questions_with_quote"],
        summary["required_ok"], summary["required_total"],
        summary["skill_consulted"], n, summary["skill_trigger_rate"]))
    for r in records:
        mark = "✓" if r["checks"]["conclusion"] else "✗"
        print("  %s %s %s | 期望 %s | 实答 %s" % (
            mark, r["id"], r["kind"], r["expected"], r["responder_conclusion"][:60]))


if __name__ == "__main__":
    main()
