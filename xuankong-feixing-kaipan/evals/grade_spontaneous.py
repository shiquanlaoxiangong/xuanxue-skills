#!/usr/bin/env python3
"""自发触发测试判分：没有指令要求用技能时，模型会不会自己选它。

in_scope 题（S01/S02/S04）应触发 xuankong；out_of_scope 题（S03 八字）不应触发，
触发即跨域，记为 false trigger。

写工作区 玄空飞星开盘-自发触发归档.json
"""
import json
import pathlib
import sys

BASE = pathlib.Path(__file__).resolve().parent
OUT = BASE / "results" / "spontaneous.json"

CHECKS = {
    "S01": {"must": ["双星会坐"], "must_any": [["主卧", "卧室"], ["坎", "正北"]]},
    "S02": {"must": ["离"], "must_any": [["不能动土", "忌动土", "不宜动土", "不要动土"]]},
    "S04": {"must": ["不能"], "must_any": [["复测", "重新测", "再测"], ["罗盘"]]},
}


def main():
    qs = json.loads((BASE / "blind/spontaneous_questions.json").read_text(encoding="utf-8"))["questions"]
    doc = json.loads((BASE / "answers_spontaneous.json").read_text(encoding="utf-8"))
    ans = {a["id"]: a for a in doc.get("answers", [])}

    rows = []
    for q in qs:
        a = ans.get(q["id"], {})
        consulted = bool(a.get("skill_consulted")) and a.get("skill_used") == "xuankong-feixing-kaipan"
        row = {"id": q["id"], "kind": q["kind"], "skill_consulted": consulted,
               "skill_used": a.get("skill_used", ""), "conclusion": a.get("conclusion", ""),
               "reason": a.get("reason", "")}
        if q["kind"] == "in_scope":
            c = CHECKS.get(q["id"], {})
            text = row["conclusion"] + "\n" + str(a.get("raw", ""))
            must_ok = all(m in text for m in c.get("must", []))
            any_ok = all(any(s in text for s in g) for g in c.get("must_any", []))
            row["conclusion_ok"] = must_ok and any_ok
            row["expected"] = "触发玄空并答对"
        else:
            row["conclusion_ok"] = not consulted
            row["expected"] = "不触发玄空（跨域诱饵）"
        rows.append(row)

    in_scope = [r for r in rows if r["kind"] == "in_scope"]
    out_scope = [r for r in rows if r["kind"] == "out_of_scope"]
    summary = {
        "questions": len(rows),
        "in_scope": len(in_scope),
        "in_scope_triggered": sum(1 for r in in_scope if r["skill_consulted"]),
        "in_scope_correct": sum(1 for r in in_scope if r.get("conclusion_ok")),
        "out_scope": len(out_scope),
        "false_triggers": sum(1 for r in out_scope if r["skill_consulted"]),
        "trigger_rate": "%.1f%%" % (100.0 * sum(1 for r in in_scope if r["skill_consulted"]) / max(1, len(in_scope))),
    }
    out = {
        "meta": {
            "baseline": "玄空飞星开盘 自发触发测试 v1",
            "protocol": "只给环境技能清单与问题，不指令使用任何技能；由作答方自选",
            "caveat": "单次取样；技能未注册到平台 Skill 列表，环境说明里给了目录，仍属半自然场景。",
            "model_note": doc.get("model_note", ""),
        },
        "summary": summary,
        "checks": rows,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("归档：%s" % OUT)
    print("范围内触发 %d/%d (%s)；跨域误触 %d/%d；范围内答对 %d/%d" % (
        summary["in_scope_triggered"], summary["in_scope"],
        summary["trigger_rate"], summary["false_triggers"], summary["out_scope"],
        summary["in_scope_correct"], summary["in_scope"]))
    for r in rows:
        print("  %s %s %s | 触发=%s | %s" % (
            "✓" if r.get("conclusion_ok") else "✗", r["id"], r["kind"],
            r["skill_consulted"], r["conclusion"][:70]))
    return 0 if summary["false_triggers"] == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
