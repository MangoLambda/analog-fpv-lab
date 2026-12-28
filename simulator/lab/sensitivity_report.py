# SPDX-License-Identifier: AGPL-3.0-or-later
"""Build a self-contained Analog FPV Lab sensitivity report from pairs.csv."""
import argparse
import csv
import json
import math
from collections import defaultdict
from pathlib import Path

METRICS = ("usable", "valid", "detail")
COUNTS = ("fields", "warmup", "matched", "active", "blocks", "changed")
RECOVERY = ("soft_fm", "sync_enabled", "rows_enabled")
ACTIVITY = ("estimated", "fs", "mvdr", "mmse", "joint", "veto")
PER_SIDE = (*METRICS, "outage", "slip", "return", "large", "edge_pct", "y_mae", "uv_mae", "wire_pct", "osd_pct", "hold")


def crossing(points):
    """Match sensitivity.py at 90%. One observation cannot bracket a threshold."""
    if len(points) < 2:
        return "—"
    ordered = sorted(points)
    failed = [i for i, (_, rate) in enumerate(ordered) if rate < .9]
    if not failed:
        return f"≤{ordered[0][0]:g}"
    if failed[-1] == len(ordered) - 1:
        return f">{ordered[-1][0]:g}"
    return f"{ordered[failed[-1]+1][0]:g}"


def prepare(rows):
    groups = defaultdict(lambda: defaultdict(dict))
    references = set()
    for r in rows:
        references.add(r.get("reference") or "upstream")
        if len(references) > 1:
            raise ValueError("Keep clean-reference versions separate")
        mode = (r["scene"], r["standard"], int(r["mhz"]), r["trial"], float(r["strength"]),
                int(r["warmup"]), int(r.get("includes_phase") or 0))
        db, seed = float(r["cnr"]), int(r["seed"])
        if not math.isfinite(db) or seed in groups[mode][db]:
            raise ValueError(f"Invalid CNR or duplicate seed for {mode}, {db:g} dB")
        item = {k: int(r[k]) for k in COUNTS}
        item.update(seed=seed, extra=float(r["extra_us"]))
        n = item["fields"]
        if not (0 < n and 0 <= item["matched"] <= n and 0 <= item["active"] <= item["blocks"]):
            raise ValueError("Invalid interval or block counts")
        # Legacy trials in a mixed sweep have blank activity columns.
        if all(r.get(k) not in ("", None) for k in ACTIVITY):
            item.update({k: int(r[k]) for k in ACTIVITY})
            if (not all(0 <= item[k] <= item["blocks"] for k in ACTIVITY)
                    or any(item["joint"] > item[k] for k in ("fs", "mvdr", "mmse"))):
                raise ValueError("Invalid combiner activity counts")
            if all(r.get(k) not in ("", None) for k in RECOVERY):
                for k in RECOVERY:
                    item[k] = int(r[k])
                    if not 0 <= item[k] <= item["blocks"]:
                        raise ValueError("Invalid recovery count")
            for key in ("Ap99_us", "Bp99_us", "Amax_us", "Bmax_us"):
                if r.get(key) not in ("", None):
                    item[key] = float(r[key])
        for s in "AB":
            for key in PER_SIDE:
                value = r[s + key]
                item[s + key] = float(value) if value else None
            if not 0 <= item[s+"detail"] <= item[s+"usable"] <= item[s+"valid"] <= n:
                raise ValueError("Inconsistent quality counts")
        groups[mode][db][seed] = item
    if not groups:
        raise ValueError("No paired observations")
    result = []
    for mode, runs in groups.items():
        points = []
        for db, seeds in sorted(runs.items()):
            records = [seeds[k] for k in sorted(seeds)]
            total = sum(r["fields"] for r in records)
            rates = {m: [sum(r[s+m] for r in records)/total for s in "AB"] for m in METRICS}
            points.append(dict(db=db, records=records, n=total, rates=rates))
        limits = {m: [crossing([(p["db"], p["rates"][m][i]) for p in points])
                      for i in range(2)] for m in METRICS}
        balanced = all(seeds.keys() == next(iter(runs.values())).keys() for seeds in runs.values())
        result.append(dict(mode=mode, points=points, limits=limits, balanced=balanced,
                           reference=next(iter(references))))
    return result


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Receiver sensitivity · Analog FPV Lab</title>
<style>
:root{--ink:#162a3b;--sub:#50677a;--a:#295ec4;--b:#00796e;--line:#dce4ec}
*{box-sizing:border-box}body{margin:0;background:#eff3f7;color:var(--ink);font:15px/1.48 system-ui,sans-serif;font-variant-numeric:tabular-nums}
main,header>div{max-width:1140px;margin:auto;padding:0 24px}
header{background:#112737;color:white}header>div,.row{display:flex;gap:12px;align-items:center;justify-content:space-between;flex-wrap:wrap}
header>div{padding-block:17px;font-weight:650}header svg{vertical-align:middle;margin-right:10px}
header small{color:#a5d9ce;letter-spacing:.1em}h1{font-size:clamp(26px,4vw,36px);letter-spacing:-.04em;margin:25px 0 12px}
h2{font-size:18px;letter-spacing:-.02em;margin:0}p{margin:8px 0;color:var(--sub)}small,label{font-size:12px;font-weight:650;color:var(--sub)}
.filters,.cards{display:grid;gap:12px;grid-template-columns:repeat(4,minmax(0,1fr))}
.cards{grid-template-columns:repeat(3,1fr);margin-top:18px}
section,.cards>div{background:white;border:1px solid var(--line);border-radius:14px;box-shadow:0 2px 5px #2342a007;padding:20px}
section{margin-top:14px}button,select{font:inherit;color:inherit;background:white;cursor:pointer;border:1px solid #bfd0dc;border-radius:8px;padding:8px 11px}
select{width:100%;margin-top:4px;font-size:15px;color:var(--ink)}button{font-weight:600;font-size:14px}
button[aria-pressed=true]{background:var(--ink);color:white;border-color:var(--ink)}
button:hover,select:hover{border-color:var(--a)}:focus-visible{outline:3px solid #dd8b1e}
.cards b{display:block;font-size:clamp(22px,3vw,30px);letter-spacing:-.04em}
.a,.cards>div:first-child b{color:var(--a)}.b,.cards>div:nth-child(2) b{color:var(--b)}
.legend{font-size:14px;font-weight:650;display:flex;gap:20px;flex-wrap:wrap;margin:17px 0 0}
#chart{width:100%;display:block;cursor:crosshair;touch-action:pan-y}
#chart text{font:12px system-ui,sans-serif;fill:var(--sub)}
#detail{display:flex;align-items:center;flex-wrap:wrap;gap:10px 22px;background:#f1f6f9;padding:10px 14px;border-radius:10px}
#point{width:auto;margin:0 0 0 6px}#detail b{font-size:17px}
.scroll{overflow:auto}table{border-collapse:collapse;width:100%;font-size:14px;white-space:nowrap;margin:12px 0}
th,td{text-align:right;padding:10px 12px;border-bottom:1px solid var(--line)}
th{background:#f2f6f8;font-size:12px;color:var(--sub)}th:first-child,td:first-child{text-align:left}
td:first-child{font-weight:650}.loss{color:#b14224;background:#fff2eb}.win{color:#006756;background:#e5f7ef}
#grid th,#grid td{text-align:center;padding:6px 4px}#grid button{width:100%;min-width:40px;border:1px solid transparent;padding:6px}
#grid button[aria-current=true],#grid button:hover{border-color:#536f8d}
#note,#guard,footer,p.hint{font-size:13px;color:var(--sub)}footer{margin:18px 0 40px}summary{cursor:pointer;font-weight:650}
@media(max-width:680px){main,header>div{padding-inline:12px}.filters{grid-template-columns:1fr 1fr}
section,.cards>div{padding:12px}.cards{gap:6px}.cards small{font-size:11px}.legend{gap:10px}header small{display:none}}
</style>
<header><div><span><svg width="41" height="24" viewBox="0 0 41 24" aria-hidden="true"><path d="M1 12H8L13 4 20 21 26 1 31 12H40" fill="none" stroke="#64e6c5" stroke-width="3" stroke-linejoin="round"/></svg>Analog FPV Lab</span><small>OFFLINE · PAIRED REPLAY</small></div></header>
<main><h1>Receiver sensitivity</h1>
<div class="filters" id="filters"></div>
<div class="cards">
<div><small>A · #49 threshold</small><b id="aLimit"></b></div>
<div><small>B · Trial threshold</small><b id="bLimit"></b></div>
<div><small>Gain · A − B</small><b id="gain"></b></div>
</div>
<p id="note"></p>
<section><div class="row"><h2>Share of scored intervals</h2>
<div id="metrics"><button value="usable">Usable</button> <button value="valid">Valid</button> <button value="detail">Detail</button></div></div>
<p class="hint" id="definition"></p>
<div class="legend"><span class="a">● A · #49</span><span id="trial" class="b"></span><span id="peer" style="color:#91532c" hidden></span><span>┄ 90% criterion</span></div>
<svg id="chart" role="img" aria-label="Success rate by sampled carrier to noise ratio. Use the CNR menu to inspect each point."></svg>
<div id="detail"><label>CNR<select id="point"></select></label><b class="a" id="aRate"></b><b class="b" id="bRate"></b><b id="peerRate" style="color:#91532c" hidden></b><span id="delta"></span><span id="pool"></span></div>
</section>
<section><div class="row"><h2 id="gridtitle"></h2><small>Field count · B − A</small></div>
<p class="hint">Each column is a sampled CNR in dB. Select a cell to inspect its paired runs below.</p>
<div class="scroll"><table id="grid"></table></div><p class="hint" id="motion"></p></section>
<section><div class="row"><h2 id="paired"></h2><small>A → B</small></div>
<div class="scroll"><table><thead><tr><th>Seed</th><th id="metricTitle"></th><th>Δ fields</th><th>Worst outage</th><th>Slip &gt; ½ line</th><th>Return</th><th>Active blocks</th><th>Changed</th></tr></thead><tbody id="seeds"></tbody></table></div>
<p id="guard"></p>
<p class="hint">Outage counts consecutive unusable intervals. Slip counts valid intervals beyond half a line. Return counts intervals until two usable fields after a scripted drop. A dash means no recovery recorded or no drop test.</p>
</section>
<section id="activity" hidden>
<div class="row"><h2 id="activityTitle"></h2><small>B · scored blocks</small></div>
<p id="joint"></p><p id="recovery" hidden></p>
<div class="scroll"><table><thead><tr><th>Seed</th><th>Blocks</th><th>Estimated</th><th>FS-MRC</th><th>MVDR</th><th>MMSE</th><th>Joint</th><th>Veto</th><th>RF P99 µs</th><th>RF max µs</th></tr></thead>
<tbody id="operations"></tbody></table></div>
<p class="hint">Estimated counts blocks with all four estimates. The three correction counts overlap. Veto counts blocks rejected by the motion guard. RF times show A → B on the host for each seed.</p>
</section>
<section><h2>Quality on matched intervals</h2><p id="severe"></p>
<div class="scroll"><table><thead><tr><th>Seed</th><th>Matched</th><th>Large errors ↓</th><th>Edges % ↑</th><th>Luma MAE ↓</th><th>Chroma MAE ↓</th><th>Wire % ↑</th><th>OSD % ↑</th><th>Host Δ µs/block</th><th>Hold µs</th></tr></thead><tbody id="quality"></tbody></table></div>
<p class="hint" id="timing"></p></section>
<footer><details open><summary>Reading the sweep</summary>
<p>Each point pools counts across seeds within this one configuration. Lost lock and missing output count against the rate. The 90% threshold is the lowest sampled CNR meeting the criterion there and at every stronger sample. Connecting lines guide the eye. No interpolation enters the threshold.</p>
<p>Lower thresholds are better. ≤ means all sampled points passed. &gt; means the strongest point failed. Gain is withheld for bounds, uneven seed coverage or single-point runs. Quality errors use only paired valid intervals, so always compare coverage too.</p>
</details><p>Analog FPV Lab / toolya — https://toolya.dev / AGPL-3.0-or-later</p></footer></main>
<script>
"use strict";
const runs=__DATA__, $=id=>document.getElementById(id);
const names={usable:"Valid with luma mean absolute error below 25.",valid:"Fresh output, locked and aligned with the clean reference, with no sample gap.",detail:"Usable with luma error below 10, wire retention ≥75% and OSD retention ≥90%."};
const pct=x=>(100*x).toFixed(1)+"%", signed=x=>(x>0?"+":"")+x;
let group,peer,metric="usable",idx=0,xs=[];
const choices=["Scene","Standard","Bandwidth","Trial"].map((name,i)=>{
  const label=document.createElement("label"),s=document.createElement("select");
  label.textContent=name;label.append(s);$("filters").append(label);s.onchange=select;return s;
});
function select(){
  let subset=runs;
  choices.forEach((s,i)=>{
    const prev=s.value,values=[...new Set(subset.map(g=>String(g.mode[i])))];
    s.replaceChildren(...values.map(v=>new Option(v+(i===2?" MHz":""),v)));
    if(values.includes(prev))s.value=prev;
    subset=subset.filter(g=>String(g.mode[i])===s.value);
  });
  group=subset[0];
  peer=group.peer==null?null:runs[group.peer];
  $("peer").hidden=$("peerRate").hidden=!peer;
  $("peer").textContent=peer?"▲ "+peer.mode[3]:"";
  const old=$("point").value;
  $("point").replaceChildren(...group.points.map(p=>new Option(p.db+" dB",p.db)));
  const match=group.points.findIndex(p=>String(p.db)===old);
  idx=match>=0?match:Math.floor(group.points.length/2);
  refresh();
}
function refresh(){
  const [a,b]=group.limits[metric],single=group.points.length===1;
  const reversal=group.points.some((p,i,all)=>i&&[0,1].some(k=>all[i-1].rates[metric][k]>=.9&&p.rates[metric][k]<.9));
  const exact=group.balanced&&!reversal&&Number.isFinite(+a)&&Number.isFinite(+b);
  $("aLimit").textContent=single?a:a+" dB";$("bLimit").textContent=single?b:b+" dB";
  $("gain").textContent=exact?signed(+(a-b).toFixed(4))+" dB":"—";
  $("note").textContent=(reversal?"Threshold reversal. Gain withheld. ":"")+
    (group.reference==="upstream"?"":"Clean reference "+group.reference+" · ")+(single?"Single sampled CNR. No threshold estimate. ":!group.balanced?"Seed coverage varies across CNR. ":"")+
    group.points.length+(single?" CNR point":" CNR points")+" · "+group.mode[5]+" warmup fields · strength "+group.mode[4];
  $("trial").textContent="◆ B · "+group.mode[3];$("definition").textContent=names[metric];
  for(const b of $("metrics").children)b.setAttribute("aria-pressed",String(metric===b.value));
  $("metricTitle").textContent=metric[0].toUpperCase()+metric.slice(1)+" / total";
  matrix();
  inspect(idx);
}
function matrix(){
  const rows=group.points.flatMap(p=>p.records),g=$("grid");
  $("gridtitle").textContent="Change in "+metric+" intervals by seed";
  g.replaceChildren();
  const head=g.createTHead().insertRow(),body=g.createTBody();
  for(const title of ["Seed",...group.points.map(p=>p.db)]){
    const cell=document.createElement("th");cell.textContent=title;head.append(cell);
  }
  for(const seed of [...new Set(rows.map(r=>r.seed))].sort((a,b)=>a-b)){
    const tr=body.insertRow();tr.insertCell().textContent=seed;
    group.points.forEach((p,i)=>{
      const cell=tr.insertCell(),r=p.records.find(d=>d.seed===seed);
      if(!r){cell.textContent="—";return}
      const d=r["B"+metric]-r["A"+metric],button=document.createElement("button");
      button.className=d<0?"loss":d>0?"win":"";
      button.textContent=signed(d);button.dataset.point=i;
      button.title=seed+" · "+p.db+" dB · A "+r["A"+metric]+" → B "+r["B"+metric]+" of "+r.fields;
      button.onclick=()=>inspect(i);cell.append(button);
    });
  }
  const fast=["fast","fast600","moving","onset"].includes(group.mode[0]);
  const failed=rows.filter(r=>r.active||r.changed||r.Avalid!==r.Bvalid).length;
  const slips=rows.filter(r=>r.Bslip>r.Aslip).length;
  $("motion").textContent=(fast?"Fast-motion guard across this sweep · "+(failed?failed+" runs diverged. ":"parity held. "):"")+
    slips+" of "+rows.length+" runs had more half-line slips on B.";
}
function plot(){
  const chart=$("chart"),w=Math.max(250,Math.floor(chart.getBoundingClientRect().width)),h=w<480?236:284;
  chart.setAttribute("viewBox","0 0 "+w+" "+h);chart.style.height=h+"px";
  const pts=group.points,lo=pts[0].db,hi=pts.at(-1).db,l=44,r=w-20,b=h-42;
  const y=v=>b-v*(b-18);
  xs=pts.map(p=>l+(r-l)*(hi===lo?.5:(p.db-lo)/(hi-lo)));
  const line=(x,Y,X,z,color,dash="")=>'<line x1="'+x+'" y1="'+Y+'" x2="'+X+'" y2="'+z+'" stroke="'+color+'" stroke-dasharray="'+dash+'"/>';
  const text=(x,y,t,a="middle")=>'<text x="'+x+'" y="'+y+'" text-anchor="'+a+'">'+t+'</text>';
  let svg="";
  for(const v of [0,.25,.5,.75,.9,1]){
    svg+=line(l,y(v),r,y(v),v===.9?"#956422":"#dce4ec",v===.9?"5 4":"");
    svg+=text(l-7,y(v)+4,Math.round(100*v)+"%","end");
  }
  svg+=line(xs[idx],14,xs[idx],b,"#8b9eb1");
  let last=-100;
  xs.forEach((x,i)=>{
    if(i===pts.length-1||(x-last>34&&r-x>31)){svg+=text(x,b+17,pts[i].db);last=x;}
  });
  svg+=text((l+r)/2,h-3,"Sampled CNR (dB)");
  if(peer){
    const coords=peer.points.map((p,i)=>[xs[i],y(p.rates[metric][1])]);
    svg+='<polyline fill="none" stroke="#91532c" stroke-width="2.5" stroke-dasharray="2 4" points="'+coords.join(" ")+'"/>';
    for(const [x,v] of coords)svg+='<path transform="translate('+x+','+v+')" d="M0 -7 L6 6 H-6Z" fill="none" stroke="#91532c" stroke-width="1.5"/>';
  }
  ["#295ec4","#00796e"].forEach((color,k)=>{
    const coords=pts.map((p,i)=>[xs[i],y(p.rates[metric][k])]);
    svg+='<polyline fill="none" stroke="'+color+'" stroke-linejoin="round" stroke-width="'+(k?2.6:3.8)+'" stroke-dasharray="'+(k?"7 4":"")+'" points="'+coords.join(" ")+'"/>';
    coords.forEach(([x,v],i)=>{
      const d=i===idx?7:4;
      svg+='<g transform="translate('+x+','+v+')" fill="'+color+'" stroke="white" stroke-width="1.4">'+
        (k?'<rect transform="rotate(45)" x="'+(-d*.62)+'" y="'+(-d*.62)+'" width="'+(d*1.24)+'" height="'+(d*1.24)+'"/>':'<circle r="'+(d+1.5)+'"/>')+'</g>';
    });
  });
  chart.innerHTML=svg;
}
function activity(point){
  const rows=point.records.filter(r=>r.estimated!=null),body=$("operations");
  $("activity").hidden=!rows.length;
  body.replaceChildren();
  if(!rows.length)return;
  $("activityTitle").textContent="Combiner activity at "+point.db+" dB";
  const keys=["blocks","estimated","fs","mvdr","mmse","joint","veto"];
  const total=k=>rows.reduce((sum,r)=>sum+r[k],0);
  $("joint").textContent="FS-MRC, MVDR and MMSE contributed to the same MRC output on "+total("joint")+" of "+total("blocks")+
    " blocks."+(rows.length===point.records.length?"":" Counters available for "+rows.length+" of "+point.records.length+" seeds.");
  const recovery=$("recovery");
  recovery.hidden=!rows.every(r=>r.soft_fm!=null);
  if(!recovery.hidden)recovery.textContent="Soft FM enabled on "+total("soft_fm")+" of "+total("blocks")+
    " blocks · Sync checks "+total("sync_enabled")+" · Row cleanup "+total("rows_enabled")+".";
  const add=values=>{
    const row=body.insertRow();
    for(const v of values)row.insertCell().textContent=v;
  };
  for(const r of rows){
    const time=k=>["A","B"].map(side=>r[side+k]?.toFixed(1)??"—").join(" → ");
    add([r.seed,...keys.map(k=>r[k]),time("p99_us"),time("max_us")]);
  }
  if(rows.length>1)add(["Total",...keys.map(total),"—","—"]);
}
function inspect(i){
  idx=i;$("point").selectedIndex=i;
  for(const cell of $("grid").querySelectorAll("button"))cell.setAttribute("aria-current",String(+cell.dataset.point===i));
  const p=group.points[i],[a,b]=p.rates[metric],runs=p.records;
  activity(p);
  $("aRate").textContent="A "+pct(a);$("bRate").textContent="B "+pct(b);
  if(peer)$("peerRate").textContent=peer.mode[3]+" "+pct(peer.points[i].rates[metric][1]);
  $("delta").textContent=signed(+((b-a)*100).toFixed(2))+" pp";
  $("pool").textContent=runs.length+" seed"+(runs.length===1?"":"s")+" · "+p.n+" intervals";
  $("paired").textContent="Seed comparison at "+p.db+" dB";
  $("seeds").replaceChildren();$("quality").replaceChildren();
  const matches=runs.reduce((v,r)=>v+r.matched,0);
  const errors=k=>runs.reduce((v,r)=>v+r.matched*r[k+"large"],0)/matches;
  const diff=matches && errors("A") ? 100*(1-errors("B")/errors("A")) : 0;
  const change=diff ? Math.abs(diff).toFixed(1)+(diff<0?"% more large errors":"% fewer large errors") : "";
  $("severe").textContent=matches ? "Pixels over 64 luma codes from clean per interval / A "+errors("A").toFixed(2)+
    " / B "+errors("B").toFixed(2)+" / "+matches+" matched. "+change : "No matched intervals at this CNR.";
  const fmt=(x,n=0)=>x==null?"—":x.toFixed(n);
  let lost=0,better=0,changed=0,active=0;
  for(const r of runs){
    const pair=(k,n)=>fmt(r["A"+k],n)+" → "+fmt(r["B"+k],n);
    const diff=r["B"+metric]-r["A"+metric],row=$("seeds").insertRow();
    lost+=diff<0;better+=diff>0;changed+=r.changed;active+=r.active;
    for(const v of [r.seed,pair(metric)+" / "+r.fields,signed(diff),pair("outage"),pair("slip"),pair("return"),r.active+" / "+r.blocks,r.changed])
      row.insertCell().textContent=v;
    row.cells[2].className=diff<0?"loss":diff>0?"win":"";
    const q=$("quality").insertRow();
    for(const v of [r.seed,r.matched+" / "+r.fields,...["large","edge_pct","y_mae","uv_mae","wire_pct","osd_pct"].map(k=>r.matched?pair(k,2):"—"),signed(+r.extra.toFixed(3)),pair("hold",2)])
      q.insertCell().textContent=v;
  }
  const fast=["fast","fast600","moving","onset"].includes(group.mode[0]);
  $("guard").textContent=better+" improved · "+lost+" regressed · "+(runs.length-lost-better)+" tied. "+
    (fast?"Fast-motion check / "+(!changed&&!active&&runs.every(r=>r.Avalid===r.Bvalid)?"parity held.":"divergence detected."):"Changed counts intervals with different pixels.");
  $("timing").textContent="Host Δ is B − A processing time per block"+(group.mode[6]?", including phase processing.":".")+
    " Row cleanup runs downstream of this timer. Hold is modeled row buffering. Neither measures CEVA throughput or glass-to-glass latency.";
  plot();
}
$("point").onchange=e=>inspect(e.target.selectedIndex);
for(const b of $("metrics").children)b.onclick=()=>{metric=b.value;refresh()};
function pick(e){
  const x=e.clientX-$("chart").getBoundingClientRect().left;
  const i=xs.reduce((n,v,i)=>Math.abs(v-x)<Math.abs(xs[n]-x)?i:n,0);
  if(i!==idx)inspect(i);
}
$("chart").onpointermove=e=>{if(e.pointerType==="mouse")pick(e)};
$("chart").onclick=pick;
window.addEventListener("resize",plot);
select();
</script></html>
"""


def render(path, overlay=None):
    def records(source):
        with source.open(encoding="utf-8-sig", newline="") as stream:
            return list(csv.DictReader(stream))

    rows = records(path)
    if overlay:
        other = records(overlay)
        # Only overlay complete, paired replays. The same sampled CNRs
        # alone do not establish the same signal or acquisition history.
        def signature(rows):
            columns = ("scene", "standard", "mhz", "seed", "cnr", "strength",
                       "warmup", "fields", "includes_phase", "baseline", "reference", "blocks",
                       "Avalid", "Ausable", "Adetail", "Areturn", "Aslip", "Aoutage")
            return sorted(tuple(r.get(k, "") for k in columns) for r in rows)

        if not all(r["baseline"] for r in rows+other) or signature(rows) != signature(other):
            raise ValueError("Mismatched sweep inputs")
        rows.extend(other)
    data = prepare(rows)
    if overlay:
        for g in data:
            peers = [i for i, h in enumerate(data) if h is not g and h["mode"][:3] == g["mode"][:3]]
            if len(peers) != 1:
                raise ValueError("Expected two trials for each configuration")
            g["peer"] = peers[0]
    if len({tuple(g["mode"][:4]) for g in data}) != len(data):
        raise ValueError("Separate strengths, warmups or timing modes into their own reports")
    payload = json.dumps(data, separators=(",", ":"), ensure_ascii=True, allow_nan=False)
    return PAGE.replace("__DATA__", payload.replace("<", "\\u003c"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("pairs", type=Path)
    parser.add_argument("--overlay", type=Path, help="Second trial on the same #49 observations")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.out.resolve() in {p.resolve() for p in (args.pairs, args.overlay) if p}:
            raise ValueError("The report needs a different path from the input")
        html = render(args.pairs, args.overlay)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(html, encoding="utf-8")
        print(f"Report written to {args.out}")
    except (OSError, ValueError, KeyError, TypeError, csv.Error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
