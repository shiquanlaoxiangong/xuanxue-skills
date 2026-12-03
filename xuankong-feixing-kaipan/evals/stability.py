#!/usr/bin/env python3
"""三轮盲答的稳定性判分：同一答案键、同一判分器，只看取样间是否一致。

读 run1/run2/run3 三份 answers，按题给出：
  三论一致（stable）／多数票正确（majority）／逐轮正确序列／引文严格与归一
写工作区 玄空飞星开盘-模型作答稳定性.json
"""
import json
import pathlib
import sys

BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / "results" / "stability.json"
sys.path.insert(0, str(BASE))
import grade as G  # noqa: E402

RUNS = [("run1", BASE / "answers.json"),
        ("run2", BASE / "answers_run2.json"),
        ("run3", BASE / "answers_run3.json")]


def main():
    questions = G.load(BASE / "blind/questions.json")["questions"]
    key = G.load(BASE / "answer_key.json")["key"]
    corpus = G.build_corpus()
    corpus_norm = G.norm_quote(corpus)

    graded = {}
    for name, path in RUNS:
        if not path.exists():
            print("缺少 %s：%s" % (name, path), file=sys.stderr)
            continue
        doc = G.load(path)
        ans = {a["id"]: a for a in doc.get("answers", [])}
        graded[name] = [G.grade_one(q, key[q["id"]], ans.get(q["id"], {}),
                                    corpus, corpus_norm) for q in questions]

    names = [n for n, _ in RUNS if n in graded]
    rows = []
    for i, q in enumerate(questions):
        seq = [graded[n][i]["checks"]["conclusion"] for n in names]
        qs = [graded[n][i]["checks"]["quote"] for n in names]
        qn = [graded[n][i]["checks"]["quote_normalized"] for n in names]
        rows.append({
            "id": q["id"],
            "kind": q["kind"],
            "expected": key[q["id"]].get("expected", ""),
            "conclusion_sequence": seq,
            "stable": len(set(seq)) == 1,
            "majority_correct": sum(seq) * 2 > len(seq),
            "quote_strict_sequence": qs,
            "quote_normalized_sequence": qn,
        })

    n = len(rows)
    per_run = {}
    for name in names:
        recs = graded[name]
        per_run[name] = {
            "correct": sum(1 for r in recs if r["checks"]["conclusion"]),
            "quote_strict": sum(1 for r in recs if r["checks"]["quote"]),
            "quote_normalized": sum(1 for r in recs if r["checks"]["quote_normalized"]),
        }
    summary = {
        "runs": names,
        "questions": n,
        "per_run": per_run,
        "stable_questions": sum(1 for r in rows if r["stable"]),
        "majority_correct": sum(1 for r in rows if r["majority_correct"]),
        "unstable_ids": [r["id"] for r in rows if not r["stable"]],
        "majority_wrong_ids": [r["id"] for r in rows if not r["majority_correct"]],
    }
    doc = {
        "meta": {
            "baseline": "玄空飞星开盘 模型作答稳定性 v1",
            "judge": "grade.py 同一判分器；三轮为独立代理，互不可见",
            "caveat": "三轮仍是同一模型族，取样只测随机性，不测跨模型泛化。",
        },
        "summary": summary,
        "checks": rows,
    }
    OUT.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
    print("归档：%s" % OUT)
    print("每轮正确：%s" % "　".join("%s %d/%d" % (k, v["correct"], n)
                                     for k, v in per_run.items()))
    print("三论一致 %d/%d；多数票正确 %d/%d；不稳定：%s" % (
        summary["stable_questions"], n, summary["majority_correct"], n,
        "、".join(summary["unstable_ids"]) or "无"))
    for r in rows:
        print("  %s %s %s | 序列 %s" % (
            "✓" if r["majority_correct"] else "✗", r["id"],
            "稳定" if r["stable"] else "波动",
            "".join("1" if x else "0" for x in r["conclusion_sequence"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
