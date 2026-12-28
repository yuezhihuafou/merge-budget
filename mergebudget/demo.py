"""Generate a self-contained sandbox using the exact same cases as analyze()."""

import json
from dataclasses import asdict

from .model import Scenario
from .solver import Table


def render(scenario: Scenario) -> str:
    table = Table(scenario)
    payload = {
        "agent_order": [c.id for c in scenario.changes],
        "scenario": {
            "base": scenario.base,
            "budgets": [asdict(b) for b in scenario.budgets],
            "changes": [asdict(c) for c in scenario.changes],
        },
        "contributions": scenario.contributions,
        "cases": [table.case(mask) for mask in range(1 << len(scenario.changes))],
        "minimal_masks": table.minimal_masks,
    }
    data = json.dumps(payload, sort_keys=True, separators=(",", ":")).replace("<", r"\u003c")
    return _PAGE.replace("<!--DATA-->", data)


_PAGE = r"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>MergeBudget · 合入预算沙箱</title>
<style>
:root {
  --ink:#16233b; --muted:#576981; --line:#dfe5ef; --blue:#3059dc;
  --green:#087554; --amber:#a7510a; --red:#b82535;
  --mono:ui-monospace,SFMono-Regular,Consolas,"Liberation Mono",monospace;
}
* { box-sizing:border-box }
body {
  margin:0; background:#f5f7fb; color:var(--ink); font:14px/1.5 system-ui,"PingFang SC","Microsoft YaHei",sans-serif;
  font-variant-numeric:tabular-nums; overflow-wrap:anywhere;
}
h1,h2,h3,p { margin:0 }
h2 { font-size:17px; letter-spacing:.01em }
h3 { font-size:14px; font-weight:600 }
button,input,label { cursor:pointer; touch-action:manipulation }
button {
  display:inline-flex; align-items:center; justify-content:center; gap:7px; border:1px solid #d4dce9;
  border-radius:8px; font:inherit; font-weight:550; color:#344560; padding:7px 13px; background:white;
}
button:hover:enabled { background:#f0f4ff; border-color:#9aadee; color:#1b46c6 }
button:disabled { color:#758298; border-color:var(--line); background:#f5f7fb; cursor:default }
button:focus-visible,input:focus-visible { outline:3px solid #617de9; outline-offset:3px }
svg { display:block; flex:none }
.icon { width:18px; height:18px; fill:none; stroke:currentColor; stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round }
.row { display:flex; align-items:center; gap:10px }
.spaced { justify-content:space-between }
.wrap { width:min(1120px,92%); margin-inline:auto }
header { background:white; border-bottom:1px solid var(--line) }
header .wrap { min-height:70px }
.brand { gap:11px }
h1 { font-size:22px; letter-spacing:-.75px; font-weight:760 }
.subtitle { margin-left:5px; padding-left:16px; border-left:1px solid var(--line); font-weight:500 }
.subtle,.subtitle { color:var(--muted) }
.offline { font-size:13px; color:var(--muted); margin-right:12px; gap:8px }
.offline::before { content:""; background:#12a674; width:7px; height:7px; border-radius:50%; box-shadow:0 0 0 4px #e3f8f0 }
main { padding-block:26px 18px }
.pair { display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); gap:20px }
.status {
  display:flex; justify-content:space-between; align-items:center; gap:10px; padding:19px 23px;
  background:#e8f8f1; color:var(--green); border:1px solid #c0e7d7; border-radius:15px;
  position:relative; overflow:hidden;
}
.status.warn { background:#fff5e5; color:var(--amber); border-color:#f2d9b0 }
.status.fail { background:#fff0f0; color:var(--red); border-color:#f3cdd1 }
.status::after {
  content:""; position:absolute; inset:0 0 0 50%; opacity:.14; pointer-events:none;
  background:radial-gradient(currentColor 1px,transparent 1px) 0 0/12px 12px;
  mask-image:linear-gradient(90deg,transparent,#000);
}
.status h2 { font-size:15px; color:var(--ink); margin-bottom:6px }
.verdict { flex-wrap:wrap; gap:4px 14px }
.verdict strong { font-size:25px; letter-spacing:-.04em; gap:8px }
.verdict small { color:#44566a; font-size:14px }
.signal { width:23px; height:23px }
.status :is(.caution,.cross),.warn .check,.fail .check { display:none }
.warn .caution,.fail .cross { display:block }
.diagram { width:126px; height:70px; position:relative; z-index:1; fill:none; stroke:currentColor; stroke-width:1.8 }
.workspace { margin-block:20px; align-items:start }
.panel { background:white; border:1px solid var(--line); border-radius:15px; box-shadow:0 2px 4px #10275204 }
.section-head { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:10px }
.section-head .icon { color:var(--blue); width:21px; height:21px }
.count { font:600 13px/1.6 var(--mono); color:#53657c; background:#eef2f8; padding:1px 8px; border-radius:6px }
.changes { overflow:hidden; align-self:stretch; display:flex; flex-direction:column }
.changes .section-head { padding:19px 21px 17px }
.tools { gap:0; border:1px solid var(--line); border-radius:8px }
.tools button { font-size:13px; border:0; padding:6px 11px; border-radius:0; background:transparent }
.tools button:first-child { border-radius:7px 0 0 7px }
.tools button:last-child { border-radius:0 7px 7px 0 }
.tools button+button { border-left:1px solid var(--line) }
.tools button[aria-pressed=true] { background:#edf2ff; color:#2047c6 }
#options { display:flex; flex:1; flex-direction:column }
.line {
  display:grid; grid-template-columns:minmax(0,1.55fr) minmax(0,1fr) minmax(64px,.67fr);
  align-items:center; gap:12px; padding:10px 22px; text-align:right;
}
.line>:first-child { text-align:left }
.legend { background:#f6f8fc; color:var(--muted); font-size:13px; padding-block:9px }
.legend span:first-child { margin-left:30px }
label.line { min-height:57px; flex:1; font-family:var(--mono) }
label.line+label { border-top:1px solid #edf0f6 }
label.line:hover { background:#f8faff }
input { margin:0 4px 0 0; width:17px; height:17px; flex-shrink:0; accent-color:var(--blue) }
.badge {
  display:inline-block; flex-shrink:0; min-width:29px; max-width:100%; border-radius:7px; padding:4px 8px;
  text-align:center; background:#ebf0ff; color:#234acb; font:700 15px/1.4 var(--mono);
}
.config { flex-wrap:wrap; gap:5px 10px; min-width:0 }
.key { color:#354663; font-size:14px }
.impact { display:flex; flex-direction:column; gap:4px; font-weight:600 }
.impact span { display:block }
.impact small { color:var(--muted); font-size:12px; font-weight:400; margin-right:6px }
.plus { color:#284fd1 }
.minus { color:var(--green) }
.unselected,.unselected :is(.impact span,.key,.badge) { color:#728096 }
.unselected .badge { background:#f0f3f8 }
.detailed .legend { display:none }
.detailed label.line {
  grid-template-columns:minmax(0,1fr) auto; gap:10px; border-top:1px solid var(--line);
  padding-block:16px;
}
.detailed .cost { white-space:nowrap; font-size:13px }
.detailed .cost::before { content:"撤回成本 "; color:var(--muted); font:12px system-ui,sans-serif }
.detailed .impact { grid-column:1/-1; grid-row:2; text-align:left; padding-left:30px; font-size:13px }
.detailed .impact span { display:flex; align-items:baseline; gap:6px; justify-content:space-between }
.detailed .impact small { min-width:0 }
.detailed .impact b { white-space:nowrap }
.readings { display:grid; gap:18px; min-width:0; align-self:stretch; grid-template-rows:auto 1fr }
.readings>section,.plans { padding:19px 23px 22px; min-width:0 }
.budget { margin-top:14px }
.budget+.budget { border-top:1px solid var(--line); padding-top:14px }
.budget .row { flex-wrap:wrap; gap:4px 9px }
.resource { font:600 15px/1.6 var(--mono) }
.measure { align-items:baseline }
.measure b { font-size:26px; line-height:1.25; letter-spacing:-.04em }
.measure .limit { font-size:16px }
.excess { font:500 13px/1.7 system-ui,sans-serif; color:#455671; background:#eff3f9; border-radius:6px; padding:1px 8px }
.excess.over { color:var(--red); background:#ffebed }
.meter { height:14px; background:#e8edf5; border-radius:4px; margin-top:12px; overflow:hidden; position:relative }
.meter::after { content:""; position:absolute; inset:0; background:repeating-linear-gradient(90deg,transparent 0 calc(2.5% - 2px),#fff 0 2.5%) }
.fill { height:100%; background:var(--blue) }
.fill.over { background:#d94754 }
.hint { font-size:13px; color:var(--muted) }
#conflicts { max-height:330px; overflow:auto; margin-top:14px }
.conflict { padding:1px 2px 1px 0; flex-wrap:wrap }
.conflict+.conflict { border-top:1px solid var(--line); margin-top:14px; padding-top:14px }
.conflict>div { flex:1; min-width:min(220px,100%) }
.members,.violation,.decision { flex-wrap:wrap; gap:8px }
.violation { font:14px/1.5 var(--mono); margin-top:10px }
.delay { margin-top:7px }
.conflict button { color:var(--blue); font-size:13px }
.empty { padding:18px 0; text-align:center; color:var(--muted) }
.plans .section-head { margin-bottom:17px }
#plans { gap:0 }
.plan { display:flex; align-items:center; justify-content:space-between; gap:16px; flex-wrap:wrap }
.plan:first-child { padding-right:24px }
.plan+.plan { border-left:1px solid var(--line); padding-left:24px }
.plan h3 { color:var(--muted); margin-bottom:9px }
.decision { gap:6px 12px }
.decision strong { font-size:17px }
.decision .ok { color:var(--green) }
.ties { color:#3658bb; font-size:13px }
.plan button { min-width:101px; padding-block:9px }
.primary:enabled { background:var(--blue); color:white; border-color:var(--blue) }
.primary:hover:enabled { background:#2044bd; color:white; border-color:#2044bd }
footer { justify-content:center; margin-top:20px; font-size:13px; color:var(--muted) }
#notice { position:fixed; bottom:16px; left:50%; transform:translateX(-50%); z-index:3; width:max-content; max-width:90%; pointer-events:none }
#notice:not(:empty) { background:#142744; color:white; border-radius:10px; padding:10px 18px; box-shadow:0 4px 16px #15233b24 }
.sr { position:absolute; overflow:hidden; clip-path:inset(50%); width:1px; height:1px; white-space:nowrap }
@media (max-width:1060px) {
  .diagram { width:88px }
  .status { padding:16px 18px }
  .plan { gap:10px }
  .line { padding-inline:16px }
  .changes .section-head { padding-inline:16px }
  .tools button { padding-inline:8px }
  .readings>section,.plans { padding-inline:18px }
}
@media (max-width:900px) {
  .diagram { display:none }
  .workspace { grid-template-columns:minmax(0,1fr) }
  .readings { grid-template-columns:repeat(2,minmax(0,1fr)); grid-template-rows:auto }
  .plan { flex-direction:column; align-items:flex-start }
  .plan button { margin-top:auto }
}
@media (max-width:660px) {
  .wrap { width:calc(100% - 28px) }
  header .wrap { min-height:60px }
  h1 { font-size:19px }
  .brand { gap:7px }
  .brand svg { width:30px }
  .offline,.subtitle { display:none }
  button { font-size:13px; min-height:36px; padding-inline:10px }
  main { padding-top:14px }
  .pair { gap:10px }
  .status { padding:13px 10px; align-items:flex-start; border-radius:12px }
  .status h2 { font-size:14px }
  .verdict { flex-direction:column; align-items:flex-start }
  .verdict strong { font-size:21px }
  .verdict small,.hint { font-size:12px }
  .signal { width:19px; height:19px }
  .workspace { margin-block:12px; gap:12px }
  .changes .section-head { padding:14px }
  .tools { width:100% }
  .tools button { flex:1; white-space:nowrap }
  .line { padding-inline:13px; gap:6px; grid-template-columns:minmax(0,1.6fr) minmax(0,.9fr) 62px }
  label.line { min-height:50px }
  .line .row { gap:6px }
  .legend { font-size:12px }
  .key { font-size:13px }
  .impact,.cost { font-size:13px }
  .readings,#plans { grid-template-columns:minmax(0,1fr); gap:12px }
  .readings>section,.plans { padding:16px 14px }
  .plan { flex-direction:row; align-items:center }
  .plan:first-child { padding:0 }
  .plan+.plan { border-top:1px solid var(--line); padding:14px 0 0; border-left:0 }
  .plan button { margin:0 }
  .plan>div { flex:1 }
  footer { font-size:12px }
}
</style>
</head>
<body>
<svg width="0" height="0" aria-hidden="true" style="position:absolute">
  <defs>
    <symbol id="pass" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="11.5" fill="currentColor"/>
      <path d="m6.8 12 3.5 3.6 7.1-7.2" fill="none" stroke="white" stroke-width="2.3" stroke-linecap="round" stroke-linejoin="round"/>
    </symbol>
    <symbol id="risk" viewBox="0 0 24 24">
      <path d="M10 3.2a2.3 2.3 0 0 1 4 0l9 15.1a2.4 2.4 0 0 1-2 3.6H3a2.4 2.4 0 0 1-2-3.6Z" fill="currentColor"/>
      <path d="M12 9v5m0 3.4v.1" stroke="white" stroke-width="2.4" stroke-linecap="round"/>
    </symbol>
    <symbol id="stop" viewBox="0 0 24 24">
      <circle cx="12" cy="12" r="11.5" fill="currentColor"/>
      <path d="m8 8 8 8m0-8-8 8" stroke="white" stroke-width="2.3" stroke-linecap="round"/>
    </symbol>
    <symbol id="node" viewBox="0 0 16 16">
      <rect x="1" y="1" width="14" height="14" rx="4" fill="white"/>
      <circle cx="8" cy="8" r="2.6" stroke="none" fill="currentColor"/>
    </symbol>
  </defs>
</svg>
<header>
  <div class="wrap row spaced">
    <div class="row brand">
      <svg width="36" height="36" viewBox="0 0 36 36" aria-hidden="true">
        <rect width="36" height="36" rx="10" fill="#3059dc"/>
        <path d="M10 10v5c0 5 8 3 8 9v2m8-16v5c0 5-8 3-8 9" fill="none" stroke="white" stroke-width="2.6"/>
        <g fill="white"><circle cx="10" cy="10" r="3.2"/><circle cx="26" cy="10" r="3.2"/><circle cx="18" cy="26" r="3.2"/></g>
      </svg>
      <h1>MergeBudget</h1><span class="subtitle">合入预算沙箱</span>
    </div>
    <div class="row">
      <span class="offline row">离线运行</span>
      <button id="reset"><svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 5v6h6M3 11a9 9 0 1 1 2.4 7.3"/></svg>恢复全选</button>
    </div>
  </div>
</header>
<main class="wrap">
  <div class="pair" aria-label="预算判定">
    <section class="status" id="current">
      <div>
        <h2>这次一起合入</h2>
        <div class="row verdict">
          <strong class="row">
            <svg class="signal check" aria-hidden="true"><use href="#pass"/></svg>
            <svg class="signal cross" aria-hidden="true"><use href="#stop"/></svg>
            <span></span>
          </strong>
          <small></small>
        </div>
      </div>
      <svg class="diagram" viewBox="0 0 128 72" aria-hidden="true">
        <path d="M19 10H34C53 10 49 36 68 36H101M19 62H34C53 62 49 36 68 36M19 36H68" opacity=".65"/>
        <use href="#node" x="5" y="2" width="16" height="16"/>
        <use href="#node" x="5" y="28" width="16" height="16"/>
        <use href="#node" x="5" y="54" width="16" height="16"/>
        <rect x="89" y="19" width="34" height="34" rx="10" fill="currentColor" opacity=".12"/>
        <rect x="94" y="24" width="24" height="24" rx="7" fill="currentColor"/>
        <path d="M101 32h10m-10 4h10m-10 4h10" stroke="white" stroke-linecap="round"/>
      </svg>
    </section>
    <section class="status" id="subsets">
      <div>
        <h2>任意顺序分批合入</h2>
        <div class="row verdict">
          <strong class="row">
            <svg class="signal check" aria-hidden="true"><use href="#pass"/></svg>
            <svg class="signal caution" aria-hidden="true"><use href="#risk"/></svg>
            <span></span>
          </strong>
          <small></small>
        </div>
      </div>
      <svg class="diagram" viewBox="0 0 128 72" aria-hidden="true">
        <path d="M14 36H113M24 36C52 36 33 10 62 10H114M24 36C52 36 33 62 62 62H114" opacity=".65"/>
        <circle cx="12" cy="36" r="6" fill="currentColor"/>
        <use href="#node" x="57" y="2" width="16" height="16"/>
        <use href="#node" x="81" y="28" width="16" height="16"/>
        <use href="#node" x="57" y="54" width="16" height="16"/>
        <use href="#node" x="106" y="2" width="16" height="16"/>
        <use href="#node" x="106" y="28" width="16" height="16"/>
        <use href="#node" x="106" y="54" width="16" height="16"/>
      </svg>
    </section>
  </div>

  <div class="pair workspace">
    <section class="panel changes">
      <div class="section-head">
        <div class="row">
          <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="6" cy="5" r="2.6"/><circle cx="6" cy="19" r="2.6"/><circle cx="18" cy="5" r="2.6"/><path d="M6 8v8m0-1c0-5 12 0 12-7"/></svg>
          <h2>并行改动</h2><span class="count" id="picked"></span>
        </div>
        <div class="row tools" role="group" aria-label="快捷选择">
          <button id="all">全部</button><button id="first">只选前三项</button><button id="none">清空</button>
        </div>
      </div>
      <div class="line legend"><span>改动 / 配置键</span><span>资源贡献</span><span>撤回成本</span></div>
      <div id="options"></div>
    </section>
    <div class="readings">
      <section class="panel">
        <div class="section-head">
          <div class="row">
            <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="M3 20h18M5 16v-4m7 4V4m7 12V8" stroke-width="2.2"/></svg>
            <h2>资源预算</h2>
          </div>
          <span class="hint">用量 / 上限</span>
        </div>
        <div id="budgets"></div>
      </section>
      <section class="panel">
        <div class="section-head">
          <div class="row">
            <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m12 3 10 17H2Zm0 6v4m0 3v.1"/></svg>
            <h2>极小超限组合</h2><span class="count" id="count"></span>
          </div>
          <span class="hint">每个真子集均通过</span>
        </div>
        <div id="conflicts"></div>
      </section>
    </div>
  </div>

  <section class="panel plans">
    <div class="section-head">
      <div class="row">
        <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><path d="m9 4-6 6 6 6M4 10h11a6 6 0 0 1 6 6v3"/></svg>
        <h2>最优撤回方案</h2>
      </div>
      <span class="hint">预览只改变当前勾选</span>
    </div>
    <div class="pair" id="plans">
      <section class="plan" id="single-plan">
        <div><h3>这次一起合入</h3><div class="row decision"></div></div>
        <button class="primary">预览撤回</button>
      </section>
      <section class="plan" id="safe-plan">
        <div><h3>任意顺序分批合入</h3><div class="row decision"></div></div>
        <button class="primary">预览撤回</button>
      </section>
    </div>
  </section>
  <footer class="row">
    <svg class="icon" viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="12" r="9"/><path d="M12 11v5m0-9v.2"/></svg>
    <span>仅检查声明的静态预算，不预测部署瞬间的资源峰值。</span>
  </footer>
  <div class="sr" role="status" aria-live="polite" aria-atomic="true" id="announcement"></div>
  <div id="notice" aria-hidden="true"></div>
  <noscript>请启用浏览器本地 JavaScript 以切换改动组合。</noscript>
</main>
<script id="mb-data" type="application/json"><!--DATA--></script>
<script>
"use strict";
const byId = id => document.getElementById(id);
const {agent_order: ids, scenario, contributions, cases, minimal_masks} =
  JSON.parse(byId("mb-data").textContent);
const full = cases.length - 1;
const members = mask => ids.filter((_, i) => mask & (1 << i));
const shortcuts = {all: full, first: full & 7, none: 0};
let selected = full;
let timer;

function element(tag, className, text) {
  const el = document.createElement(tag);
  el.className = className;
  if (text !== undefined) el.textContent = text;
  return el;
}

// Stack long contributions below the change ID to keep large integers together.
const detailed = scenario.budgets.length > 1 ||
  contributions.some(row => row.some(value => String(Math.abs(value)).length > 7));
byId("options").closest("section").classList.toggle("detailed", detailed);
byId("first").disabled = ids.length < 3;
byId("reset").disabled = byId("all").disabled = !ids.length;
const controls = scenario.changes.map((change, i) => {
  const label = element("label", "line");
  const identity = element("span", "row");
  const input = element("input", "");
  input.type = "checkbox";
  input.value = change.id;
  input.addEventListener("change", () => {
    const bit = 1 << i;
    show(input.checked ? selected | bit : selected & ~bit);
  });
  const config = element("span", "row config");
  config.append(element("span", "badge", change.id),
                element("span", "key", Object.keys(change.delta).join(", ")));
  identity.append(input, config);
  const impact = element("span", "impact");
  contributions[i].forEach((value, j) => {
    const line = element("span", value > 0 ? "plus" : value < 0 ? "minus" : "subtle");
    const name = scenario.budgets[j].id;
    line.append(element("small", detailed ? "" : "sr", name),
                element("b", "", (value > 0 ? "+" : "") + value));
    impact.append(line);
  });
  label.append(identity, impact, element("span", "cost", change.cost));
  byId("options").append(label);
  return input;
});
if (!controls.length) byId("options").append(element("p", "empty", "场景中没有改动，仅检查基线。"));

function verdict(id, style, title, detail) {
  const block = byId(id);
  block.className = "status " + style;
  block.querySelector("strong span").textContent = title;
  block.querySelector("small").textContent = detail;
}

function excess(row) {
  return element("span", "excess" + (row.over ? " over" : ""), "超额 " + row.over);
}

function budget(row, i) {
  const card = element("div", "budget");
  const top = element("div", "row spaced");
  const resource = element("div", "row");
  resource.append(element("span", "resource", row.id),
                  element("span", "hint", "基线 " + cases[0].usage[i].used));
  const measure = element("div", "row measure");
  measure.append(element("b", "", row.used), element("span", "limit subtle", "/ " + row.limit), excess(row));
  top.append(resource, measure);
  const meter = element("div", "meter");
  meter.setAttribute("aria-hidden", "true");
  const fill = element("div", row.over ? "fill over" : "fill");
  fill.style.width = (row.over ? 100 : row.limit ? row.used * 100 / row.limit : 0) + "%";
  meter.append(fill);
  card.append(top, meter);
  return card;
}

function conflict(mask) {
  const item = element("div", "row spaced conflict");
  const info = element("div", "");
  const tags = element("div", "row members");
  const names = members(mask);
  names.forEach((name, i) => {
    if (i) tags.append(element("span", "subtle", "+"));
    tags.append(element("span", "badge", name));
  });
  info.append(tags);
  for (const row of cases[mask].usage) {
    if (!row.over) continue;
    const line = element("div", "row violation");
    line.append(element("span", "", row.id), element("span", "", row.used + " / " + row.limit), excess(row));
    info.append(line);
  }
  if (cases[selected].ok) {
    const delayed = members(selected ^ mask);
    info.append(element("p", "hint delay", "若 " + delayed.join("、") + " 推迟合入，这组改动就会超限。"));
  }
  const button = element("button", "", "只看这组");
  button.setAttribute("aria-label", "只看这组 " + names.join("、"));
  button.onclick = () => {
    show(mask, "已选中 " + names.join("、"));
    controls[ids.indexOf(names[0])].focus();
  };
  item.append(info, button);
  return item;
}

function plan(id, result) {
  const block = byId(id);
  const detail = block.querySelector(".decision");
  const button = block.querySelector("button");
  const names = result.remove;
  const action = names.length ? "撤回 " + names.join("、") : "无需撤回";
  detail.replaceChildren(element("strong", names.length ? "" : "ok", action),
                         element("span", "subtle", "成本 " + result.cost));
  if (result.ties > 1) detail.append(element("span", "ties", "共 " + result.ties + " 个并列方案"));
  button.disabled = !names.length;
  button.setAttribute("aria-label", "预览撤回 · " + block.querySelector("h3").textContent + " · " + action);
  button.onclick = () => {
    let next = selected;
    for (const name of names) next &= ~(1 << ids.indexOf(name));
    show(next, "已预览" + action);
    byId("reset").focus();
  };
}

function show(mask, message = "") {
  selected = mask;
  const result = cases[mask];
  const conflicts = minimal_masks.filter(m => (m & mask) === m);
  const selectedCount = members(mask).length;
  controls.forEach((input, i) => {
    input.checked = Boolean(mask & (1 << i));
    input.closest("label").classList.toggle("unselected", !input.checked);
  });
  const active = !mask ? "none" : mask === full ? "all" : mask === shortcuts.first ? "first" : "";
  for (const id of Object.keys(shortcuts)) byId(id).setAttribute("aria-pressed", String(id === active));
  byId("picked").textContent = selectedCount + " / " + ids.length;
  byId("count").textContent = conflicts.length;
  const failed = result.usage.filter(row => row.over);
  verdict("current", result.ok ? "" : "fail", result.ok ? "通过" : "超限",
          result.ok ? "所有预算均在上限内" : failed.length + " 条预算超出上限");
  verdict("subsets", result.all_subsets_ok ? "" : "warn", result.all_subsets_ok ? "通过" : "有风险",
          result.all_subsets_ok ? "所有子组合均通过" : "存在 " + conflicts.length + " 组极小超限组合");
  byId("budgets").replaceChildren(...result.usage.map(budget));
  byId("conflicts").replaceChildren(...conflicts.map(conflict));
  if (!conflicts.length) byId("conflicts").append(element("p", "empty", "当前选择中没有超限组合。"));
  plan("single-plan", result.rollback.current);
  plan("safe-plan", result.rollback.all_subsets);
  byId("announcement").textContent = [message, "已选 " + selectedCount + " 项",
    "本次合入" + (result.ok ? "通过" : "超限"), "分批合入" + (result.all_subsets_ok ? "通过" : "有风险"),
    ...result.usage.map(r => r.id + " 用量 " + r.used + "，上限 " + r.limit + "，超额 " + r.over)].join("。");
  clearTimeout(timer);
  byId("notice").textContent = message;
  if (message) timer = setTimeout(() => { byId("notice").textContent = ""; }, 2400);
}

for (const [id, mask] of Object.entries(shortcuts)) byId(id).onclick = () => show(mask);
byId("reset").onclick = () => show(full, "已恢复全选");
show(full);
</script>
</body>
</html>
"""
