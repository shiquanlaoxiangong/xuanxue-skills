# -*- coding: utf-8 -*-
"""生成「音法低可靠字清单」HTML（全部复核版）。

口径（2026-10-25 两批复核完成后）：
  音法 581 字 = 虫部 110 + 疒部 98 + 其余已复核拒判 373
  · 复核中已转出 51 字：
      50 字 →「义·本包」（本包按物象推出，分强/中/弱三档）
       1 字（巽）→「义」（《说卦》巽为木，有明文）
    原音法 632 = 现余 581 + 转出 51
  · 拒判 373 字：审过、确认字义指不出物，音法值仍留但标「不可用」
  · 虫 110 / 疒 98：未复核（分类部与疾病义，一般不入名）

分档不再做人工三档（★/○/×），改按 REFUSE_GROUPS 的原因分组——理由可核，
比「我觉得这字能入名」更硬。
"""
import csv
import re
import pathlib
import sys

BASE = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE / "scripts"))
TSV = BASE / "assets/data/常用汉字五行属性查询.tsv"
OUT = BASE / "assets/data/音法低可靠字清单.html"

from yifa_benbao import YIFA_BENBAO, REFUSE_GROUPS  # noqa: E402
from build_dict import yin_pai  # noqa: E402
from yifa import YIFA  # noqa: E402

raw = list(csv.DictReader(open(TSV, encoding="utf-8"), delimiter="\t"))
rows = {r["简体"]: r for r in raw}

yin = [r for r in raw if r["判定"] in ("音", "音·拒判")]
n_yin = len(yin)
n_chong = sum(1 for r in yin if r["部首"] == "虫")
n_bing = sum(1 for r in yin if r["部首"] == "疒")
refused = [r for r in yin if r["简体"] not in YIFA_BENBAO
           and r["部首"] not in ("虫", "疒")]
n_refuse = len(refused)
n_fix = len(YIFA_BENBAO)


def yunfu(z):
    m = re.search(r"韵腹(\w)→", rows[z]["注"])
    return m.group(1) if m else ""


# ── 一、补判对照：原音法值 → 本包值 ────────────────────────────
fix = []
for z, (wx, dang, why) in YIFA_BENBAO.items():
    _, fu, old = yin_pai(z)
    fix.append((z, old, wx, dang, why))
n_chg = sum(1 for x in fix if x[1] != x[2])

fix_rows = "\n".join(
    f"<tr data-z='{z}'><td class='zi'>{z}</td><td class='wx'>{old}</td>"
    f"<td class='ar'>→</td><td class='wx new'>{wx}</td>"
    f"<td><span class='dg {dang}'>{dang}</span></td>"
    f"<td class='why'>{why}</td></tr>"
    for (z, old, wx, dang, why)
    in sorted(fix, key=lambda x: ("强中弱".index(x[3]), x[0]))
)

# ── 二、义法（有古籍明文）——共 29 字，其中巽是本次从音法转入 ──
yifa_items = [(z, rows[z]["五行"],
               (YIFA[z][1] if z in YIFA else f"双属／裁定条目：{rows[z]['注'][:60]}"))
              for z in sorted(rows) if rows[z]["判定"] == "义"]
yifa_html = "\n".join(
    f"<tr data-z='{z}'><td class='zi'>{z}</td><td class='wx new'>{wx}</td>"
    f"<td><span class='dg 强'>{'本次转入' if z == '巽' else '原有'}</span></td>"
    f"<td class='why'>{why}</td></tr>"
    for (z, wx, why) in yifa_items
)

# ── 三、拒判分组 ──────────────────────────────────────────────
refuse_rows = "\n".join(
    f"<tr><td class='why'>{k}</td><td>{sum(1 for c in v if c in rows)}</td>"
    f"<td style='font-size:15px;line-height:1.7'>{v}</td></tr>"
    for k, v in REFUSE_GROUPS.items()
    if any(c in rows for c in v)
)

chong_chars = "".join(sorted(r["简体"] for r in yin if r["部首"] == "虫"))
bing_chars = "".join(sorted(r["简体"] for r in yin if r["部首"] == "疒"))

HTML = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>音法低可靠字清单 · 全部复核版</title>
<style>
:root{{--bg:#f6f5f2;--card:#fff;--line:#e3e0d9;--ink:#23211d;--ink2:#5c5851;--ink3:#8f8a80;
--warn:#b4442c;--warnbg:#fdf3f0;--ok:#3f6b4a;--okbg:#f1f6f0;--accent:#7a6a4f;}}
*{{box-sizing:border-box}}
body{{margin:0;padding:28px 22px 60px;background:var(--bg);color:var(--ink);
font:15px/1.65 -apple-system,"PingFang SC","Microsoft YaHei",sans-serif;}}
.page{{max-width:1060px;margin:0 auto}}
h1{{font-size:23px;margin:0 0 6px;letter-spacing:.5px}}
.sub{{color:var(--ink3);font-size:13px;margin:0 0 22px}}
.stats{{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:18px}}
.stat{{background:var(--card);border:1px solid var(--line);border-radius:9px;padding:11px 16px;min-width:100px}}
.stat b{{display:block;font-size:21px;font-weight:600;line-height:1.3}}
.stat span{{font-size:12px;color:var(--ink3)}}
.stat.k1 b{{color:var(--ok)}} .stat.k2 b{{color:#8a3a2a}} .stat.k3 b{{color:var(--ink2)}}
.warn{{background:var(--warnbg);border:1px solid #eccfc6;border-left:4px solid var(--warn);
border-radius:7px;padding:14px 18px;margin:0 0 16px}}
.warn h3{{margin:0 0 8px;font-size:15px;color:var(--warn)}}
.warn p{{margin:5px 0;font-size:13.5px;color:#6b4034}}
.warn code{{background:#fff;border:1px solid #eccfc6;border-radius:4px;padding:1px 5px;
font:12.5px/1.5 "SF Mono",Consolas,monospace;color:#8a3a2a}}
.ok{{background:var(--okbg);border:1px solid #d5e3d4;border-left:4px solid var(--ok);
border-radius:7px;padding:14px 18px;margin:0 0 18px}}
.ok h3{{margin:0 0 8px;font-size:15px;color:var(--ok)}}
.ok p{{margin:5px 0;font-size:13.5px;color:#3d5443}}
.ok b{{color:#2f5a3a}}
.card{{background:var(--card);border:1px solid var(--line);border-radius:11px;
padding:18px 20px 8px;margin:0 0 18px}}
.card h2{{margin:0 0 4px;font-size:17px;display:flex;align-items:baseline;gap:9px}}
.num{{font-size:12.5px;font-weight:400;color:#fff;background:var(--accent);
border-radius:20px;padding:1px 9px}}
.desc{{margin:0 0 12px;font-size:13px;color:var(--ink2)}}
table{{width:100%;border-collapse:collapse;font-size:13.5px}}
th{{text-align:left;font-weight:500;font-size:12px;color:var(--ink3);
border-bottom:1px solid var(--line);padding:6px 8px;white-space:nowrap}}
td{{padding:5px 8px;border-bottom:1px solid #f0eeea;vertical-align:top}}
td.zi{{font-size:19px;line-height:1.2;width:40px}}
td.wx{{color:var(--warn);font-weight:600;white-space:nowrap}}
td.wx.new{{color:var(--ok)}}
td.ar{{color:var(--ink3);padding:5px 2px}}
td.why{{color:var(--ink2);font-size:12.5px;line-height:1.5}}
tbody tr:hover{{background:#faf9f6}}
.dg{{font-size:11.5px;border-radius:3px;padding:1px 6px;white-space:nowrap}}
.dg.强{{background:#dfeedd;color:#37603c}}
.dg.中{{background:#eef0dd;color:#6b6f2f}}
.dg.弱{{background:#f0e9e0;color:#7a6244}}
#q{{width:100%;padding:10px 14px;border:1px solid var(--line);border-radius:8px;
font-size:14px;margin-bottom:18px;background:var(--card);color:var(--ink)}}
#q:focus{{outline:2px solid #cfc6b2;outline-offset:-1px}}
details.card{{padding-bottom:18px}}
summary{{cursor:pointer;font-size:14px;font-weight:500;color:var(--ink2)}}
.legend{{font-size:12.5px;color:var(--ink3);margin-top:8px;line-height:1.8}}
.legend code{{background:#efece5;border-radius:3px;padding:1px 5px;
font:12px/1.5 "SF Mono",Consolas,monospace}}
.big{{font-size:16px;line-height:2;letter-spacing:1px;word-break:break-all;color:var(--ink2)}}
</style></head><body><div class="page">

<h1>音法低可靠字清单 · 全部复核版</h1>
<p class="sub">数据源：常用汉字五行属性查询（GB2312 6763 字）· 判定＝「音」的全部 {n_yin} 字 · 2026-10-25 全部逐字复核完毕</p>

<div class="stats">
  <div class="stat"><b>{n_yin}</b><span>音法低可靠总数</span></div>
  <div class="stat k1"><b>{n_fix}</b><span>补判·义·本包</span></div>
  <div class="stat k1"><b>{len(yifa_items)}</b><span>义法·有明文</span></div>
  <div class="stat k2"><b>{n_refuse}</b><span>复核后拒判</span></div>
  <div class="stat k3"><b>{n_chong + n_bing}</b><span>虫 {n_chong} + 疒 {n_bing}</span></div>
</div>

<div class="warn">
  <h3>音法的五行是按韵母染的，不是判出来的</h3>
  <p>规则链是「取韵腹 → 配五音 → 转五行」，韵腹只有 a/e/i/o/u/ü 六类，所以<b>同韵腹必同五行</b>：</p>
  <p><code>a→土</code> <code>e→火</code> <code>i→木</code> <code>o→金</code> <code>u→水</code> <code>ü→木</code></p>
  <p>举例：<b>文·亨·尊·顺·舜·登·臻</b>全是 en/eng 韵，全判火；<b>建·延·千·颜·端·冕·典</b>全是 a 韵腹，全判土。
  这跟字义无关，只跟读音有关。</p>
</div>

<div class="ok">
  <h3>复核结果：{n_fix + 1} 字转判、{n_refuse} 字拒判，音法低可靠 632 → {n_yin}</h3>
  <p>补判的 {n_fix} 字里，<b>{n_chg} 字五行与原音法值不同</b>（{n_chg}/{n_fix}，{n_chg / n_fix:.0%}），
  只有 {n_fix - n_chg} 字碰巧一致。<b>按韵母给的五行，可靠度约等于猜</b>——这个数字就是音法的失效率。</p>
  <p>其中强档 {sum(1 for x in fix if x[3] == '强')} 字、中档 {sum(1 for x in fix if x[3] == '中')} 字可用于起名补缺；
  弱档 {sum(1 for x in fix if x[3] == '弱')} 字只作参照，不进候选。</p>
  <p>拒判的 {n_refuse} 字，字义<b>根本指不出一个物</b>（虚词、数词、纯动作、抽象性状、称谓、死亡义、鬼神、身体部位…）。
  硬判就是编，所以明确拒绝——音法值仍留档，但标注「本包已复核·拒判」，<b>不可用</b>。
  正确回答是「此字无五行依据」，不是拿韵母值凑数。</p>
</div>

<input id="q" placeholder="搜字或部首，例如：文 / 頁 / 彡">

<section class="card">
  <h2>一、补判：音法值 → 本包按物象判定 <span class="num">{n_fix} 字</span></h2>
  <p class="desc">判定来源由「音」改为「义·本包」。依据写作「本包判据·档位」，<b>没有一句古籍直接说这些字属某行</b>——
  是本包按字义所指之物，用五方／五色／五志／五虫／五体等配属推出来的。<b>弱档不用于起名补缺。</b></p>
  <div class="wrap"><table>
    <thead><tr><th>字</th><th>原音法值</th><th></th><th>本包判定</th><th>档位</th><th>依据</th></tr></thead>
    <tbody>
{fix_rows}
    </tbody>
  </table></div>
</section>

<details class="card">
  <summary>附：义法（有古籍明文）{len(yifa_items)} 字 —— 这些不是推演，是明文</summary>
  <p class="desc" style="margin-top:10px">「义」与「义·本包」是两回事：前者能指出一句直接的古籍（《洪范》《说卦》《素问》），
  后者只有字义、没有明文。<b>不许合称。</b>这 {len(yifa_items)} 字里只有「巽」是本次从音法转入，其余本来就走义法。</p>
  <div class="wrap"><table>
    <thead><tr><th>字</th><th>五行</th><th>来源</th><th>明文</th></tr></thead>
    <tbody>
{yifa_html}
    </tbody>
  </table></div>
</details>

<details class="card" open>
  <summary>二、拒判 {n_refuse} 字，按原因分组（音法值不可用）</summary>
  <p class="desc" style="margin-top:10px">这些字全部逐字审过。<b>「审过不判」与「没查过」是两回事。</b>
  分组只解释理由，不参与判定。</p>
  <div class="wrap"><table>
    <thead><tr><th>原因</th><th>字数</th><th>字</th></tr></thead><tbody>
{refuse_rows}
    </tbody></table></div>
</details>

<details class="card">
  <summary>三、虫部 {n_chong} 字（未复核，分类部）</summary>
  <p class="desc" style="margin-top:10px">虫部是<b>唯一的分类部</b>：成虫有翅判火、爬虫判土、介壳判金、假虫按字义。
  字典收录范围外的虫部字（蚯蚓、蟑螂）直接返回「未定」，不猜。以下 {n_chong} 字属字形无法归类、退回音法者。</p>
  <p class="big">{chong_chars}</p>
</details>

<details class="card">
  <summary>四、疒部 {n_bing} 字（未复核，疾病义）</summary>
  <p class="desc" style="margin-top:10px">疒部字义均为疾病症状，一般不用于姓名，未逐字复核。</p>
  <p class="big">{bing_chars}</p>
</details>

<p class="legend">
补判 {n_fix} 字可直接查：<code>python scripts/chaxun.py --rule 义·本包</code><br>
拒判理由全部写在 <code>scripts/yifa_benbao.py</code> 的 REFUSE_GROUPS 里，按原因分组，可核可改。<br>
<b>弱档 {sum(1 for x in fix if x[3] == '弱')} 字只作参照，不用于起名补五行</b>——它们只有方位、器物材质或通假这类间接关联。
</p>

</div>
<script>
const q=document.getElementById('q');
q.addEventListener('input',()=>{{
  const v=q.value.trim();
  document.querySelectorAll('tbody tr').forEach(tr=>{{
    if(!v){{tr.style.display='';return;}}
    const z=tr.dataset.z||'';
    tr.style.display=(z===v||(!z&&tr.textContent.includes(v)))?'':'none';
  }});
}});
</script>
</body></html>
"""

OUT.write_text(HTML, encoding="utf-8")
print(f"写出 {OUT}  ({len(HTML)/1024:.0f} KB)")
print(f"音法 {n_yin} = 虫 {n_chong} + 疒 {n_bing} + 拒判 {n_refuse}")
print(f"补判 {n_fix}（强 {sum(1 for x in fix if x[3]=='强')} / 中 {sum(1 for x in fix if x[3]=='中')}"
      f" / 弱 {sum(1 for x in fix if x[3]=='弱')}），改行 {n_chg}（{n_chg/n_fix:.0%}）")
print(f"义法 {len(yifa_items)} 字")
