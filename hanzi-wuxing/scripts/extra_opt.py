# -*- coding: utf-8 -*-
"""可选扩展：打赏组件（**不随市场发行包发布**）。

来历：当初为「上架前加个打赏入口」而写。2026-10-26 判定——平台变现只有买断/订阅，
没有「自愿打赏」这个品类，技能包内嵌个人收款码有被判为「绕过平台支付渠道、私下收款」
的风险。因此**市场版不带**，本文件已从 gen_html.py 剥离，且不进 dist 发行包。

发行包里 gen_html.py 用 try/except 导入本模块，导入失败就走空实现，页面上不留任何
打赏痕迹（无 CSS、无 HTML、无 JS）。换句话说：删掉这个文件，功能就彻底消失。

自用要重新打开（比如只放自己网站上）：
1. 收款码放到 assets/收款码-微信.png 或 assets/收款码-支付宝.png（jpg 亦可）
2. python scripts/gen_html.py
3. 页面右下角出现入口；想再关掉，把 DONATE_ENABLED 改成 False
"""
import base64
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# ---------------------------------------------------------------- 打赏模块
# 这是一个**离线单文件 HTML**：没有后端、没有支付回调，因此它无法验证「钱到没到」。
# 所以本模块只做三件事：给出收款码、让用户自选金额、在本机记一笔。
# 它**不会**也**不该**显示「支付成功」——那是在替微信/支付宝断言一件我们看不到的事。
#
# 收款码放在下列任一位置即可，构建时自动内嵌为 base64（保持单文件、可离线打开）：
#   assets/收款码-微信.png   assets/收款码-支付宝.png
#   assets/qr-wechat.png     assets/qr-alipay.png
# 两张都没有 → 整个打赏入口不渲染，构建时打印提示。
#
# 本文件是**自用可选件**：存在且 DONATE_ENABLED=True 才渲染；把它改成 False 或直接
# 删掉本文件，功能即彻底消失。市场发行包（dist/）不带本文件。
DONATE_ENABLED = True

DONATE_QR_CANDIDATES = {
    "wechat": ["assets/收款码-微信.png", "assets/qr-wechat.png", "assets/收款码-微信.jpg"],
    "alipay": ["assets/收款码-支付宝.png", "assets/qr-alipay.png", "assets/收款码-支付宝.jpg"],
}
DONATE_PRESETS = [6, 18, 28, 66, 128]
DONATE_MAX = 2000

DONATE_CSS = """/* ===== 打赏：右下浮动入口 ===== */
.dz-fab{position:fixed;right:22px;bottom:22px;z-index:60;display:flex;align-items:center;gap:7px;
  padding:11px 17px;border-radius:26px;border:1px solid var(--line);background:var(--card);
  color:var(--ink);font-size:13px;font-family:inherit;cursor:pointer;
  box-shadow:0 4px 16px rgba(43,42,38,.13);transition:transform .18s,box-shadow .18s}
.dz-fab:hover{transform:translateY(-2px);box-shadow:0 8px 22px rgba(43,42,38,.2)}
.dz-fab .dot{width:7px;height:7px;border-radius:50%;background:#c0392b}
@media(max-width:560px){.dz-fab{right:14px;bottom:14px;padding:10px 14px;font-size:12px}}
/* ===== 弹层 ===== */
.dz-mask{position:fixed;inset:0;z-index:80;background:rgba(30,29,26,.44);
  display:flex;align-items:center;justify-content:center;padding:18px;
  opacity:0;pointer-events:none;transition:opacity .2s}
.dz-mask.on{opacity:1;pointer-events:auto}
.dz-box{position:relative;width:100%;max-width:432px;background:var(--card);
  border:1px solid var(--line);border-radius:12px;padding:24px 24px 18px;
  box-shadow:0 20px 56px rgba(43,42,38,.3);transform:translateY(12px);
  transition:transform .2s;max-height:92vh;overflow:auto}
.dz-mask.on .dz-box{transform:none}
.dz-x{position:absolute;top:12px;right:14px;border:0;background:none;font-size:22px;
  line-height:1;color:var(--dim);cursor:pointer;padding:4px 6px;font-family:inherit}
.dz-x:hover{color:var(--ink)}
.dz-box h3{margin:0 0 8px;font-family:"Songti SC","SimSun",serif;font-size:21px;letter-spacing:.04em}
.dz-lead{margin:0 0 18px;color:#5d5a52;font-size:13px;line-height:1.75}
.dz-amts{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
.dz-amt{flex:0 0 auto;min-width:66px;padding:10px 12px;border:1px solid var(--line);
  border-radius:7px;background:#fff;color:var(--ink);font-size:15px;font-family:inherit;
  cursor:pointer;transition:.15s}
.dz-amt:hover{border-color:#c9c3b3}
.dz-amt.on{border-color:var(--huo);background:#fdf1ef;color:var(--huo);font-weight:600}
.dz-custom{display:flex;align-items:center;gap:6px;margin:0 0 14px;padding:9px 12px;
  border:1px solid var(--line);border-radius:7px;background:#fff}
.dz-custom span{color:var(--dim);font-size:15px}
.dz-custom input{flex:1;border:0;outline:none;font-size:15px;font-family:inherit;
  color:var(--ink);background:none;min-width:0}
.dz-tabs{display:flex;gap:6px;margin-bottom:12px}
.dz-tab{flex:1;padding:9px;border:1px solid var(--line);border-radius:7px;background:#fff;
  color:var(--dim);font-size:13px;font-family:inherit;cursor:pointer;transition:.15s}
.dz-tab.on{border-color:var(--shui);background:#eef4f9;color:var(--shui);font-weight:600}
.dz-qr{text-align:center;padding:6px 0 4px}
.dz-qr img{width:188px;height:188px;object-fit:contain;border:1px solid var(--line);
  border-radius:10px;background:#fff;padding:6px}
.dz-qrhint{margin-top:9px;font-size:12px;color:#6d6a60;line-height:1.7}
.dz-qrhint b{color:var(--huo)}
.dz-done{display:block;width:100%;margin-top:16px;padding:12px;border:0;border-radius:8px;
  background:var(--huo);color:#fff;font-size:15px;font-family:inherit;cursor:pointer;
  letter-spacing:.04em;transition:.15s}
.dz-done:hover:not(:disabled){background:#a93226}
.dz-done:disabled{background:#ded9cc;color:#a29d8f;cursor:not-allowed}
.dz-note{margin:12px 0 0;font-size:11.5px;color:var(--dim);line-height:1.7}
.dz-log{margin-top:12px;padding-top:11px;border-top:1px dashed var(--line);
  font-size:12px;color:var(--dim);display:flex;justify-content:space-between;
  align-items:center;gap:8px;flex-wrap:wrap}
.dz-log b{color:var(--ink)}
.dz-clear{border:0;background:none;color:var(--dim);font-size:11.5px;cursor:pointer;
  text-decoration:underline;font-family:inherit;padding:0}
.dz-thanks{text-align:center;padding:14px 4px 6px}
.dz-thanks .big{font-size:34px;line-height:1;margin-bottom:12px}
.dz-thanks h4{margin:0 0 8px;font-size:17px;font-weight:600}
.dz-thanks p{margin:0 auto 14px;font-size:13px;color:#5d5a52;line-height:1.8;max-width:300px}
.dz-again{padding:9px 18px;border:1px solid var(--line);border-radius:7px;background:#fff;
  color:var(--dim);font-size:13px;font-family:inherit;cursor:pointer}
"""

DONATE_HTML = """<button class="dz-fab" id="dzFab" type="button" aria-label="打赏支持这个工具">
  <span class="dot"></span>打赏
</button>

<div class="dz-mask" id="dzMask" aria-hidden="true">
  <div class="dz-box" role="dialog" aria-modal="true" aria-labelledby="dzTitle">
    <button class="dz-x" id="dzClose" type="button" aria-label="关闭">×</button>

    <div id="dzMain">
      <h3 id="dzTitle">请作者喝杯茶</h3>
      <p class="dz-lead">这个查询工具免费、无广告、不联网，数据全在你本机。<br>
        如果它帮到了你，可以随意打赏一点，金额多少都算心意。</p>

      <div class="dz-amts" id="dzAmts"></div>

      <div class="dz-custom hidden" id="dzCustom">
        <span>¥</span>
        <input id="dzAmtInput" type="number" min="1" step="1" inputmode="numeric"
               placeholder="输入 1–2000 的整数">
      </div>

      <div class="dz-tabs">
        <button class="dz-tab on" type="button" data-ch="wechat">微信</button>
        <button class="dz-tab" type="button" data-ch="alipay">支付宝</button>
      </div>

      <div class="dz-qr">
        <img id="dzQr" alt="收款码">
        <div class="dz-qrhint" id="dzQrHint"></div>
      </div>

      <button class="dz-done" id="dzDone" type="button" disabled>我已完成打赏</button>

      <p class="dz-note">
        收款码是静态的，<b>金额需要你在付款页自己填</b>——所以这里选金额只是帮你记一笔，
        并不会替你填好。<br>
        打赏记录只存在你这台电脑的浏览器里，作者那边收不到通知，也不会看到你的任何信息。
      </p>

      <div class="dz-log">
        <span id="dzStat">本机尚无记录</span>
        <button class="dz-clear" id="dzClear" type="button">清除本机记录</button>
      </div>
    </div>

    <div class="dz-thanks hidden" id="dzThanks">
      <div class="big">🍵</div>
      <h4>谢谢你</h4>
      <p id="dzThanksMsg"></p>
      <p class="dz-note" style="margin-bottom:14px">
        这一笔只记在你这台电脑上。如果你愿意让作者知道，可以把下面这句发给他。
      </p>
      <button class="dz-again" id="dzCopy" type="button">复制打赏凭证</button>
      <button class="dz-again" id="dzBack" type="button">再打赏一次</button>
    </div>
  </div>
</div>

<script>
(function(){
  "use strict";
  var QR = __DZ_QR__;
  var PRESETS = __DZ_PRESETS__;
  var MAX = __DZ_MAX__;
  var KEY = "hwx.donate.v1";

  var el = function(id){ return document.getElementById(id); };
  var amt = 0, ch = "wechat", custom = false;

  function load(){
    try { return JSON.parse(localStorage.getItem(KEY) || "[]") || []; }
    catch(e){ return []; }
  }
  function save(list){
    try { localStorage.setItem(KEY, JSON.stringify(list)); } catch(e){}
  }
  function yuan(n){ return "¥" + n; }

  // ---- 金额按钮
  var box = el("dzAmts");
  PRESETS.forEach(function(v){
    var b = document.createElement("button");
    b.className = "dz-amt"; b.type = "button"; b.dataset.a = v; b.textContent = yuan(v);
    box.appendChild(b);
  });
  var cb = document.createElement("button");
  cb.className = "dz-amt"; cb.type = "button"; cb.dataset.a = "0"; cb.textContent = "自定义";
  box.appendChild(cb);

  box.addEventListener("click", function(e){
    var b = e.target.closest(".dz-amt"); if(!b) return;
    box.querySelectorAll(".dz-amt").forEach(function(x){ x.classList.remove("on"); });
    b.classList.add("on");
    var v = +b.dataset.a;
    custom = (v === 0);
    el("dzCustom").classList.toggle("hidden", !custom);
    amt = custom ? (parseInt(el("dzAmtInput").value, 10) || 0) : v;
    if(custom) el("dzAmtInput").focus();
    sync();
  });

  el("dzAmtInput").addEventListener("input", function(e){
    var raw = e.target.value.replace(/[^0-9]/g, "");
    if(raw !== e.target.value) e.target.value = raw;
    var v = parseInt(raw, 10) || 0;
    if(v > MAX){ v = MAX; e.target.value = String(MAX); }
    amt = v; sync();
  });

  // ---- 支付渠道
  document.querySelectorAll(".dz-tab").forEach(function(t){
    t.addEventListener("click", function(){
      document.querySelectorAll(".dz-tab").forEach(function(x){ x.classList.remove("on"); });
      t.classList.add("on"); ch = t.dataset.ch; paintQr();
    });
  });

  function paintQr(){
    var src = QR[ch];
    var img = el("dzQr");
    if(src){ img.src = src; img.style.display = "block"; }
    else { img.removeAttribute("src"); img.style.display = "none"; }
    var name = ch === "wechat" ? "微信" : "支付宝";
    el("dzQrHint").innerHTML = amt
      ? "请用<b>" + name + "</b>扫码，并在付款页手动输入 <b>" + yuan(amt) + "</b>"
      : "请先用" + name + "扫码，金额在付款页自行填写";
  }

  function sync(){
    el("dzDone").disabled = !(amt >= 1 && amt <= MAX);
    paintQr();
  }

  // ---- 记录
  function renderLog(){
    var list = load();
    var stat = el("dzStat");
    if(!list.length){ stat.textContent = "本机尚无记录"; el("dzClear").style.display = "none"; return; }
    var sum = list.reduce(function(a,b){ return a + (+b.amt || 0); }, 0);
    stat.innerHTML = "本机已支持 <b>" + list.length + "</b> 次 · 累计 <b>" +
                     yuan(sum) + "</b>";
    el("dzClear").style.display = "";
  }

  el("dzClear").addEventListener("click", function(){
    if(!confirm("清除本机打赏记录？这只是删掉这台电脑上的记账，不影响你已经付过的款。")) return;
    try { localStorage.removeItem(KEY); } catch(e){}
    renderLog();
  });

  // ---- 打开 / 关闭
  function open(){
    el("dzMask").classList.add("on");
    el("dzMask").setAttribute("aria-hidden", "false");
    el("dzMain").classList.remove("hidden");
    el("dzThanks").classList.add("hidden");
    renderLog(); paintQr();
    el("dzClose").focus();
  }
  function close(){
    el("dzMask").classList.remove("on");
    el("dzMask").setAttribute("aria-hidden", "true");
  }
  el("dzFab").addEventListener("click", open);
  el("dzClose").addEventListener("click", close);
  el("dzMask").addEventListener("click", function(e){ if(e.target === el("dzMask")) close(); });
  document.addEventListener("keydown", function(e){
    if(e.key === "Escape" && el("dzMask").classList.contains("on")) close();
  });

  // ---- 完成：记账 + 反馈
  el("dzDone").addEventListener("click", function(){
    var rec = {
      t: new Date().toISOString(),
      amt: amt,
      ch: ch
    };
    var list = load();
    list.push(rec);
    save(list);

    el("dzMain").classList.add("hidden");
    el("dzThanks").classList.remove("hidden");
    el("dzThanksMsg").textContent =
      "已记下 " + yuan(amt) + "（" + (ch === "wechat" ? "微信" : "支付宝") +
      "）。如果付款页显示成功，那就真的到了。";
    renderLog();
  });

  el("dzBack").addEventListener("click", function(){
    el("dzThanks").classList.add("hidden");
    el("dzMain").classList.remove("hidden");
  });

  el("dzCopy").addEventListener("click", function(){
    var list = load();
    var last = list[list.length - 1] || {};
    var txt = "《常用汉字五行属性查询》打赏凭证：" + yuan(last.amt || amt) +
              "，" + (last.ch === "alipay" ? "支付宝" : "微信") +
              "，" + new Date().toLocaleString("zh-CN") +
              "。谢谢你支持这个免费工具。";
    var done = function(){ el("dzCopy").textContent = "已复制"; 
      setTimeout(function(){ el("dzCopy").textContent = "复制打赏凭证"; }, 1600); };
    if(navigator.clipboard && navigator.clipboard.writeText){
      navigator.clipboard.writeText(txt).then(done, function(){ prompt("复制这句：", txt); });
    } else { prompt("复制这句：", txt); }
  });

  renderLog();
  paintQr();
})();
</script>

"""


def build_extra(verbose=True):
    """返回 (css, html)。硬开关关闭或无收款码时返回 ('','')——不影响发布。"""
    import base64
    if not DONATE_ENABLED:
        if verbose:
            print("  · 打赏功能已关闭（DONATE_ENABLED = False，合规决定），不渲染。")
        return "", ""
    qr = {}
    for ch, cands in DONATE_QR_CANDIDATES.items():
        for rel in cands:
            full = os.path.join(ROOT, rel.replace("/", os.sep))
            if os.path.exists(full):
                with open(full, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("ascii")
                ext = "jpeg" if rel.lower().endswith((".jpg", ".jpeg")) else "png"
                qr[ch] = f"data:image/{ext};base64,{b64}"
                break
    if not qr:
        if verbose:
            print("  · 未检测到收款码（assets/收款码-微信.png / 收款码-支付宝.png），"
                  "打赏入口已跳过。放好图片重跑本脚本即出现。")
        return "", ""
    import json
    html = (DONATE_HTML
            .replace("__DZ_QR__", json.dumps(qr, ensure_ascii=False))
            .replace("__DZ_PRESETS__", json.dumps(DONATE_PRESETS))
            .replace("__DZ_MAX__", str(DONATE_MAX)))
    if verbose:
        got = "、".join("微信" if k == "wechat" else "支付宝" for k in qr)
        print(f"  · 打赏入口已启用（渠道：{got}）")
    return DONATE_CSS, html

