# -*- coding: utf-8 -*-
"""mingli-growth 内置回归：校验纪律、id 冲突、feedback 不改历史、统计口径。"""

import io
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from growth import engine as E  # noqa: E402

fail = 0
tmp = tempfile.mkdtemp(prefix="growtest-")


def ok(cond, msg):
    global fail
    if not cond:
        fail += 1
        print("FAIL " + msg)
    else:
        print("PASS " + msg)


# 1 正常写入
r = E.append(tmp, {"pkg": "test", "domain": "婚姻", "claim": "明年动", "target_year": 2027},
             "prediction")
ok(r["id"], "自动生成 id：%s" % r["id"])
ok(r["verdict"] == "pending", "默认 pending")

# 2 跨域拒绝
try:
    E.append(tmp, {"pkg": "test", "domain": "婚姻|居住", "claim": "动", "target_year": 2027,
                   "made_on": "2026-11-18"}, "prediction")
    ok(False, "跨域应被拒")
except ValueError as e:
    ok("跨域" in str(e), "跨域被拒")

# 3 立规日前的旧账不判死
e2, w2 = E.validate({"id": "X", "pkg": "t", "domain": "婚姻|居住", "claim": "动",
                     "target_year": 1979, "made_on": "2026-11-03"}, "prediction")
ok(not e2 and any(x["code"] == "CROSS_DOMAIN_LEGACY" for x in w2), "旧账只告警")

# 4 id 冲突拒绝，且不覆盖
try:
    E.append(tmp, {"id": r["id"], "pkg": "test", "domain": "财务", "claim": "另一条",
                   "target_year": 2027}, "prediction")
    ok(False, "id 冲突应被拒")
except ValueError as e:
    ok("已存在" in str(e), "id 冲突被拒")

# 5 feedback 追加，不改原行
E.add_feedback(tmp, r["id"], "hit", "确实搬家了", "2027-06-01")
rows, _ = E.read_store(tmp)
orig = [x for x in rows if x["id"] == r["id"]][0]
ok(orig["verdict"] == "pending", "原行 verdict 未被改写")
ok(E.effective(rows)[r["id"]] == "hit", "判读由 feedback 生效")

# 6 统计：feedback 行不进分母
st = E.stats(rows)
one = [s for s in st if s["pkg"] == "test"][0]
ok(one["hit"] == 1 and one["scored"] == 1 and one["rate"] == 1.0,
   "统计正确 hit=%d scored=%d rate=%s" % (one["hit"], one["scored"], one["rate"]))

# 7 无结论字段判 invalid
e3, _ = E.validate({"id": "Y", "sizhu": ["甲子", "乙丑", "丙寅", "丁卯"]}, "bazi-case")
ok(any(x["code"] == "NO_CONCLUSION" for x in e3), "无结论判 invalid")

# 8 旧台账中文键可识别
ok(E.guess_profile({"id": "Z", "四柱": ["甲子"]}) == "sanming-case", "中文键档案识别")

# 9 幂等：同库连读两次结果一致
a = json.dumps(E.stats(E.read_store(tmp)[0]), ensure_ascii=False, sort_keys=True)
b = json.dumps(E.stats(E.read_store(tmp)[0]), ensure_ascii=False, sort_keys=True)
ok(a == b, "读取幂等")

shutil.rmtree(tmp, ignore_errors=True)
print("\n结果：失败 %d" % fail)
sys.exit(1 if fail else 0)
