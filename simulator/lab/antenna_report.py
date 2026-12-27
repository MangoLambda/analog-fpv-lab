# SPDX-License-Identifier: AGPL-3.0-or-later
"""Create a standalone offline report from antenna_bench.py's matrix.csv."""
import argparse
import csv
import json
import math
from pathlib import Path


def read_matrix(path):
    labels = "case trial standard mhz seed"
    counts = "fields matched changed blocks active Avalid Bvalid"
    values = "Alarge Blarge Ay_mae By_mae Auv_mae Buv_mae extra_us delta_buffer_mean_us"
    keys = (labels + " " + counts + " " + values).split()
    rows = []
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        missing = set(keys) - set(reader.fieldnames or [])
        if missing:
            raise ValueError("missing columns " + ", ".join(sorted(missing)))
        for i, row in enumerate(reader, 2):
            if None in row or any(row[k] in (None, "") for k in (labels + " " + counts).split()):
                raise ValueError(f"incomplete row {i}")
            r = {k: row[k] for k in labels.split()}
            r.update((k, int(row[k])) for k in counts.split())
            if (min(r[k] for k in counts.split()) < 0 or r["active"] > r["blocks"] or
                    max(r["Avalid"], r["Bvalid"], r["changed"]) > r["fields"] or
                    r["matched"] > min(r["Avalid"], r["Bvalid"])):
                raise ValueError(f"invalid counts in row {i}")
            for k in values.split():
                if row[k] == "" and (k == "delta_buffer_mean_us" or (k[0] in "AB" and not r["matched"])):
                    r[k] = None
                elif row[k] is None or not math.isfinite(value := float(row[k])) or (k[0] in "AB" and value < 0):
                    raise ValueError(f"invalid {k} in row {i}")
                else:
                    r[k] = value
            rows.append(r)
    if not rows:
        raise ValueError("empty matrix")
    return rows


PAGE = r"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'">
<title>Four-antenna comparison · Analog Lab</title>
<style>
:root{color-scheme:dark;--dim:#adc1cb;--mint:#90eac6;--bad:#ffac91;--line:#30434e;--panel:#14252e}
*{box-sizing:border-box}
body{background:#0c151c;color:#f2f7fa;margin:auto;padding:clamp(16px,4vw,50px);max-width:1440px;font:15px/1.55 system-ui,sans-serif}
header{letter-spacing:.15em;font:600 14px monospace;color:var(--mint)}
h1,h2{letter-spacing:-.035em;line-height:1.15;margin:20px 0 8px}h1{font-size:clamp(29px,4vw,46px)}h2{margin-top:32px}
p,label{color:var(--dim)}p{max-width:94ch;margin:6px 0 16px}
form,.line{display:flex;gap:12px;flex-wrap:wrap;align-items:end}
label{display:grid;font-size:13px;gap:4px;flex:1 1 130px;min-width:0}
button,select,.scroll,.stats{border:1px solid var(--line);border-radius:8px;background:var(--panel)}
button,select{padding:9px 12px;color:#fff;font:inherit;cursor:pointer;min-width:0;font-size:15px}
button:hover,select:hover,:focus-visible{border-color:var(--mint)}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(155px,100%),1fr));padding:16px;gap:16px;margin-top:20px;color:var(--dim);font-size:13px}
strong{display:block;font-size:23px;color:#fff;letter-spacing:-.02em}
.scroll{overflow:auto;max-height:65vh}table{width:100%;border-spacing:0;white-space:nowrap;font:14px/1.45 ui-monospace,monospace}
td,th{text-align:right;padding:10px 12px;border-bottom:1px solid var(--line)}
th{position:sticky;top:0;z-index:2;background:#213640;color:var(--dim);font:600 13px system-ui}
td:first-child,th:first-child{text-align:left;position:sticky;left:0;background:#1a2e39}
th:first-child{z-index:3}tr:hover td{background:#243a44}.good{color:var(--mint)}.bad{color:var(--bad)}
.line{justify-content:space-between;align-items:center;margin:25px 0 6px}.line h2{margin:0}.line label{flex:0 1 265px}
</style>
<main>
<header>ANALOG LAB / FOUR ANTENNAS</header>
<h1>Receiver comparison</h1>
<p>A is upstream. B runs the selected experiment on the same samples. Each comparison counts once, including when several trials share a baseline.</p>
<form id="filters"></form>
<div class="stats" id="stats" aria-live="polite"></div>
<h2>Results by case</h2>
<p>Positive percentages mean less error. Each reduction is 100 × (A − B) / A using means weighted by matched intervals. Hover over a percentage for both means. A dash means unavailable data or two zero errors. “New” means error increased from zero.</p>
<p>Orange validity counts flag a loss in at least one run, even if the total held steady. Orange changed counts flag fast fading, including acquisition from a clean signal. Active shows the share of blocks processed by B’s correction.</p>
<div class="scroll" tabindex="0" aria-label="Results by case"><table id="summary"></table></div>
<div class="line"><h2>Individual runs</h2><label>Show<select id="view"><option value="review">Runs to review</option>
<option value="loss">Fewer valid intervals</option><option value="fast">Changes in fast fading</option>
<option value="worse">Higher paired error</option><option value="all">Every run</option></select></label></div>
<p>Review includes any validity loss, higher paired error, missing matches or changed pictures in fast fading. Changes alone do not indicate a regression. Changed counts include unmatched intervals.</p>
<div class="scroll" tabindex="0" aria-label="Individual runs"><table id="runs"></table></div>
<h2>Timing limits</h2>
<p>Host time is the mean B−A RF cost per block, weighted by block count. Trials that change the channel filter or repair phase include the shared phase processing time for both paths. Row cleanup is timed separately. CPU load and parallel jobs affect it. Buffering is the largest reported mean B−A hold for a run. The row model excludes combining cost. Neither measure predicts on-device or glass-to-glass latency.</p>
</main>
<script id="matrix" type="application/json">__DATA__</script>
<script>
const $=id=>document.getElementById(id), data=JSON.parse($('matrix').textContent), filters={};
const add=(parent,tag,text='')=>{const e=document.createElement(tag);e.textContent=text;parent.append(e);return e};
const sum=(rows,f)=>rows.reduce((s,r)=>s+f(r),0), count=(rows,k)=>sum(rows,r=>r[k]);
const fast=r=>['fast','fast600','weak600','fade_echo','rapid_echo','moving','onset'].includes(r.case);
const metrics=['large','y_mae','uv_mae'], worse=r=>r.matched && metrics.some(k=>r['B'+k]>r['A'+k]);
const tests={loss:r=>r.Bvalid<r.Avalid,fast:r=>fast(r)&&r.changed,worse,all:()=>true};
tests.review=r=>tests.loss(r)||tests.fast(r)||worse(r)||!r.matched;
for(const [k,label] of Object.entries({trial:'Trial',case:'Case',standard:'Standard',mhz:'Bandwidth',seed:'Seed'})){
 const s=filters[k]=add(add($('filters'),'label',label),'select');s.add(new Option('All',''));
 for(const v of [...new Set(data.map(r=>r[k]))].sort((a,b)=>a.localeCompare(b,'en',{numeric:true})))
  s.add(new Option(v+(k==='mhz'?' MHz':''),v));
 s.onchange=render;
}
const reset=add($('filters'),'button','Reset');reset.type='button';
reset.onclick=()=>{$('filters').reset();$('view').value='review';render()};$('view').onchange=render;
function table(id,groups,detail){
 const t=$(id);t.replaceChildren();
 const headings=['Case','Trial',...(detail?['Standard','MHz','Seed']:['Runs']),'Valid A → B','Matched / total','Changed','Large','Luma','Chroma','Active','Host Δ µs','Buffer Δ µs'];
 const head=add(add(t,'thead'),'tr');headings.forEach(h=>add(head,'th',h));const body=add(t,'tbody');
 if(!groups.length)add(add(body,'tr'),'td','No runs in this selection').colSpan=headings.length;
 for(const rows of groups){
  const r=rows[0],tr=add(body,'tr'),cell=(v,c='')=>{const el=add(tr,'td',v);el.className=c;return el};
  const n=k=>count(rows,k),m=n('matched'),blocks=n('blocks');
  cell(r.case);cell(r.trial);
  if(detail){cell(r.standard);cell(r.mhz);cell(r.seed)}else cell(rows.length);
  cell(n('Avalid')+' → '+n('Bvalid'),rows.some(tests.loss)?'bad':'');
  cell(m+' / '+n('fields'));cell(n('changed'),rows.some(tests.fast)?'bad':'');
  for(const k of metrics){
   if(!m){cell('—');continue}
   const mean=side=>sum(rows,x=>x.matched*x[side+k])/m,a=mean('A'),b=mean('B');
   const v=a?(a>b?'+':'')+(100*(a-b)/a).toFixed(2)+'%':b?'New':'—';
   cell(v,b>a?'bad':b<a?'good':'').title='A '+a.toFixed(4)+' → B '+b.toFixed(4);
  }
  cell(blocks?(100*n('active')/blocks).toFixed(1)+'%':'—');
  cell(blocks?(sum(rows,x=>x.extra_us*x.blocks)/blocks).toFixed(2):'—');
  const hold=rows.map(x=>x.delta_buffer_mean_us).filter(v=>v!==null);cell(hold.length?Math.max(...hold).toFixed(2):'—');
 }
}
function render(){
 const rows=data.filter(r=>Object.entries(filters).every(([k,s])=>!s.value||r[k]===s.value));
 const stats=$('stats');stats.replaceChildren();
 const stat=(label,v)=>{const box=add(stats,'div');add(box,'strong',v);add(box,'span',label)};
 stat('Runs',rows.length);stat('Matched intervals',count(rows,'matched')+' / '+count(rows,'fields'));
 stat('Runs losing validity',rows.filter(tests.loss).length);stat('Runs with higher error',rows.filter(worse).length);
 stat('Changed in fast fading',count(rows.filter(fast),'changed')+' / '+count(rows.filter(fast),'fields'));
 const groups=new Map();
 for(const r of rows){const k=JSON.stringify([r.case,r.trial]);if(!groups.has(k))groups.set(k,[]);groups.get(k).push(r)}
 table('summary',[...groups.values()],false);
 const loss=r=>r.Avalid-r.Bvalid;
 table('runs',rows.filter(tests[$('view').value]).sort((a,b)=>loss(b)-loss(a)).map(r=>[r]),true);
}
render();
</script></html>"""


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("matrix", type=Path)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.out.resolve() == args.matrix.resolve():
        p.error("choose a separate output file")
    try:
        data = json.dumps(read_matrix(args.matrix), separators=(",", ":"), allow_nan=False)
        args.out.write_text(PAGE.replace("__DATA__", data.replace("<", r"\u003c")), encoding="utf-8")
    except (OSError, csv.Error, ValueError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
