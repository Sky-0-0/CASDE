import math, pathlib, re, sys
if (ROOT := str(pathlib.Path(__file__).resolve().parents[1])) not in sys.path: sys.path.insert(0, ROOT)
import orjson, polars, streamlit
from Modules.Extractors import ArchiveGuard, AuthorityExtractor, DeltaExtractor
from Modules.Inference import InferenceRuntime
from Utilities import Configuration

# ------- Styles ------- #
_CSS = """<style>
html,body,[class*="css"],.stApp{background:#090A0D!important;color:#F3F4F6!important}
header[data-testid="stHeader"]{background:transparent}
.block-container{max-width:1360px;padding:.5rem 1.25rem 2rem 1.25rem!important}
iframe{border:0!important;width:100%!important}
div[data-testid="stMetric"]{background:#13161C;border:1px solid #232730;border-radius:6px;padding:12px 16px}
div.stButton>button[kind="primary"]{background:#E7E2D8;color:#090A0D;border:1px solid #E7E2D8;font-weight:600;border-radius:4px}
.eyebrow{font-family:'JetBrains Mono',Consolas,monospace;font-size:.72rem;text-transform:uppercase;letter-spacing:.08em;color:#E7E2D8;margin-bottom:.1rem}
.stitle{font-size:1.15rem;font-weight:600;color:#F3F4F6;margin-bottom:.2rem}
.ssub{font-size:.84rem;color:#9CA3AF;margin-bottom:.9rem}
hr.orule{border:none;border-top:1px solid #232730;margin:1.75rem 0 1.25rem 0}
</style>"""

# ------- Page (Obsidian + Stone) ------- #
_PAGE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="UTF-8"/><meta name="viewport" content="width=device-width,initial-scale=1.0"/>
<style>
:root{--bg:#090A0D;--card:#13161C;--hover:#191D26;--line:#232730;--stone:#E7E2D8;--ink:#090A0D;--txt:#F3F4F6;--sub:#9CA3AF;--dim:#6B7280;--blue:#3B82F6;--amber:#F59E0B;--green:#10B981;--red:#EF4444}
*{box-sizing:border-box;margin:0;padding:0}
body{background:var(--bg);color:var(--txt);font-family:'Inter',-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;-webkit-font-smoothing:antialiased;line-height:1.45}
.mono{font-family:'JetBrains Mono',Consolas,'Cascadia Code',ui-monospace,monospace;font-variant-numeric:tabular-nums}
.wrap{max-width:1360px;margin:0 auto;padding:2.25rem .25rem 2rem .25rem;display:flex;flex-direction:column;gap:2rem}
.hdr{padding-bottom:1.5rem;border-bottom:1px solid var(--line);display:flex;align-items:flex-end;justify-content:space-between;gap:1rem}
.hdr h1{font-size:26px;font-weight:600;letter-spacing:-.025em;line-height:1.2}
.hdr p{margin-top:6px;font-size:14px;color:var(--sub)}
.hpill{display:inline-flex;align-items:center;padding:6px 12px;border-radius:6px;background:var(--card);border:1px solid var(--line);font-size:12px;color:var(--stone);white-space:nowrap}
@media(max-width:1024px){.hdr{flex-direction:column;align-items:flex-start}}
.kpis{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:1.15rem}
.g12{display:grid;grid-template-columns:repeat(12,minmax(0,1fr));gap:1.5rem}
.c7{grid-column:span 7}.c5{grid-column:span 5}.stretch{align-items:stretch}.start{align-items:start}
@media(max-width:1024px){.kpis{grid-template-columns:repeat(2,minmax(0,1fr))}.c7,.c5{grid-column:span 12}}
@media(max-width:640px){.kpis{grid-template-columns:1fr}}
.card{background:var(--card);border:1px solid var(--line);border-radius:6px;overflow:hidden}
.pad{padding:1.35rem 1.4rem}.pad-lg{padding:1.5rem 1.6rem}
.flex-col{display:flex;flex-direction:column}.between{justify-content:space-between}
.sec-hd{padding:1.1rem 1.35rem;border-bottom:1px solid var(--line);display:flex;flex-wrap:wrap;align-items:center;justify-content:space-between;gap:.75rem}
.sec-hd h2,.sec-hd h3{font-size:1rem;font-weight:600}
.sec-hd p{font-size:.78rem;color:var(--sub);margin-top:.2rem}
.pill-btn{font-size:.75rem;font-weight:500;padding:.35rem .7rem;border-radius:4px;border:1px solid var(--line);background:transparent;color:var(--sub);cursor:pointer;transition:.15s}
.pill-btn:hover{color:var(--txt);border-color:#343A46}
.pill-btn.active{background:var(--stone);color:var(--ink);border-color:var(--stone);font-weight:600}
.pills{display:inline-flex;flex-wrap:wrap;align-items:center;gap:.375rem}
.sep{padding-right:.5rem;border-right:1px solid var(--line)}
.tbl-wrap{overflow-x:auto;flex:1}
table{width:100%;border-collapse:collapse;text-align:left}
thead tr{border-bottom:1px solid var(--line);font-size:11px;font-weight:500;text-transform:uppercase;letter-spacing:.05em;color:var(--dim)}
th,td{padding:.82rem .7rem}th:first-child,td:first-child{padding-left:1.1rem}th:last-child,td:last-child{padding-right:1.1rem}
tbody tr{border-top:1px solid var(--line);font-size:.8rem}
.tr{text-align:right}.fw5{font-weight:500}.fw6{font-weight:600}.trunc{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.c-blue{color:var(--blue)}.c-amber{color:var(--amber)}.c-green{color:var(--green)}.c-red{color:var(--red)}.c-stone{color:var(--stone)}.c-sub{color:var(--sub)}.c-dim{color:var(--dim)}
.matrix-row,.triage-row{border-left:3px solid transparent;cursor:pointer;transition:.12s}
.matrix-row:hover,.triage-row:hover{background:var(--hover)}
.matrix-row.selected,.triage-row.selected{background:#171B24;border-left-color:var(--stone)}
.leg{display:flex;flex-wrap:wrap;align-items:center;gap:1rem;margin:.9rem 0;font-size:.75rem;color:var(--sub)}
.dot{width:10px;height:10px;border-radius:2px;display:inline-block;margin-right:.35rem;vertical-align:middle}
.track{position:relative;height:1.65rem;background:var(--bg);border:1px solid var(--line);border-radius:4px;display:flex;align-items:center}
.bar{height:100%;border-radius:3px 0 0 3px;opacity:.88;transition:width .28s cubic-bezier(.22,1,.36,1)}
.ci-line{position:absolute;top:50%;transform:translateY(-50%);height:2px;background:var(--txt)}
.ci-cap{position:absolute;top:50%;transform:translateY(-50%);width:2px;height:10px;background:var(--txt)}
.foot-note{margin-top:1.1rem;padding-top:.9rem;border-top:1px solid var(--line);font-size:.75rem;line-height:1.55;color:var(--sub)}
.shap-row{display:grid;grid-template-columns:4fr 7fr 1fr;align-items:center;gap:.75rem}
.shap-bar{height:.85rem;background:var(--bg);border:1px solid var(--line);border-radius:3px;overflow:hidden}
.tag{padding:2px 7px;font-size:10px;font-weight:500;border-radius:4px;border:1px solid}
.tag-b{color:var(--blue);background:rgba(59,130,246,.1);border-color:rgba(59,130,246,.25)}
.tag-a{color:var(--amber);background:rgba(245,158,11,.1);border-color:rgba(245,158,11,.25)}
.tag-r{color:var(--red);background:rgba(239,68,68,.15);border-color:rgba(239,68,68,.3)}
.box{margin-top:1rem;padding:.85rem;border-radius:6px;background:var(--bg);border:1px solid var(--line);display:flex;align-items:center;justify-content:space-between;gap:.75rem}
footer{font-size:11px;color:var(--dim);line-height:1.5}
::-webkit-scrollbar{width:5px;height:5px}::-webkit-scrollbar-track{background:var(--bg)}::-webkit-scrollbar-thumb{background:var(--line);border-radius:3px}
</style></head>
<body><div class="wrap">
<header class="hdr">
<div><h1>CASDE — Supply-Chain Release Signal Audit</h1><p id="hSub"></p></div>
<span id="hPill" class="hpill mono"></span>
</header>

<section id="kpis" class="kpis"></section>

<section class="g12 stretch">
<div class="c7 card flex-col">
<div class="sec-hd"><div><h2>Causal Falsification Matrix</h2><p>Select any stratum or 2&times;2 cell row to inspect its comparison</p></div><span class="mono c-dim" style="font-size:.75rem">Package-Level Aggregation</span></div>
<div class="tbl-wrap"><table><thead><tr><th>Stratum</th><th class="tr">Packages (Pos/Total)</th><th class="tr c-blue">Auth AUC</th><th class="tr c-amber">Delta AUC</th><th class="tr c-green">Fusion AUC</th><th class="tr">Fusion PR-AUC</th></tr></thead><tbody id="mBody"></tbody></table></div></div>

<div class="c5 card pad flex-col between"><div>
<div class="sec-hd" style="padding:0 0 .9rem 0"><div><h3 id="cTitle"></h3><p id="cSub"></p></div>
<div class="pills"><button type="button" class="pill-btn md active" onclick="S.V='sel';Tog('md',this,Chart)">Selected Row</button><button type="button" class="pill-btn md" onclick="S.V='cells';Tog('md',this,Chart)">All 4 Cells</button></div></div>
<div class="leg"><span><i class="dot" style="background:var(--blue)"></i>Authority</span><span><i class="dot" style="background:var(--amber)"></i>Capability Delta</span><span><i class="dot" style="background:var(--green)"></i>Joint Fusion</span></div>
<div id="chart"></div></div>
<div class="foot-note"><strong class="c-stone">Key Finding:</strong> <span id="finding"></span></div></div>
</section>

<section class="card pad-lg">
<div class="sec-hd" style="padding:0 0 1rem 0"><div><h2>Conditional Feature Importance via TreeSHAP</h2><p>Top 12 model features ranked by mean absolute log-odds contribution (<span class="mono" style="color:var(--txt)">|SHAP|</span>) across Out-of-Fold Fusion predictions</p></div>
<div class="pills"><button type="button" class="pill-btn rg active" onclick="S.R='global';Tog('rg',this,Shap)">Global (All Releases)</button><button type="button" class="pill-btn rg" onclick="S.R='broken';Tog('rg',this,Shap)">Broken Provenance</button><button type="button" class="pill-btn rg" onclick="S.R='preserved';Tog('rg',this,Shap)">Preserved Provenance</button></div></div>
<div class="leg" style="justify-content:space-between;margin:.85rem 0"><div style="display:flex;gap:1.25rem;flex-wrap:wrap"><span><i class="dot" style="background:var(--blue)"></i>Release Authority Family</span><span><i class="dot" style="background:var(--amber)"></i>Capability Delta Family</span></div><div id="fam" class="mono c-stone"></div></div>
<div id="shap" style="display:flex;flex-direction:column;gap:.65rem;margin-top:.75rem"></div>
</section>

<section class="g12 start">
<div class="c7 card">
<div class="sec-hd"><div><h2>Flagged Release Triage Queue</h2><p id="tCount"></p></div>
<div class="pills"><div id="eco" class="pills sep"></div><div class="pills"><button type="button" class="pill-btn thr active" onclick="S.T=.5;Tog('thr',this,Triage)">0.50–0.85 Triage</button><button type="button" class="pill-btn thr" onclick="S.T=.85;Tog('thr',this,Triage)">&ge; 0.85 Quarantine</button></div></div></div>
<div class="tbl-wrap"><table><thead><tr><th>Package &amp; Version Transition</th><th>Ecosystem</th><th>Causal Cell</th><th class="tr c-blue">Auth</th><th class="tr c-amber">Delta</th><th class="tr">Fusion</th><th class="tr">Status</th></tr></thead><tbody id="tBody"></tbody></table></div></div>

<div class="c5 card pad">
<div class="sec-hd" style="padding:0 0 .9rem 0;align-items:flex-start"><div style="min-width:0"><span class="c-sub" style="font-size:.75rem;font-weight:500">Per-Release Inspection</span><h3 id="dPkg" class="mono trunc" style="font-size:1rem;margin-top:.2rem"></h3><p id="dVer" class="mono" style="margin-top:.2rem"></p></div>
<div class="tr" style="flex-shrink:0"><span class="c-dim" style="display:block;font-size:10px;text-transform:uppercase;letter-spacing:.05em">OOF Risk</span><span id="dScore" class="mono fw6" style="font-size:1.45rem"></span></div></div>
<div class="box"><div><span class="c-dim" style="display:block;font-size:10px;text-transform:uppercase;letter-spacing:.05em">Triage Recommendation</span><span id="dRec" class="mono fw6 c-stone" style="font-size:.82rem;margin-top:.2rem;display:block"></span></div><span id="dTag" class="mono fw5"></span></div>
<div style="margin-top:1.1rem"><div style="display:flex;justify-content:space-between;font-size:.75rem;color:var(--sub);margin-bottom:.65rem"><span class="fw5" style="color:var(--txt)">Active Features (non-zero)</span><span class="mono c-dim" style="font-size:11px">net_* are log1p</span></div><div id="dFeat" style="display:flex;flex-direction:column;gap:.45rem"></div>
<p class="c-dim" style="margin-top:.9rem;font-size:11px">Per-release SHAP &phi; activates automatically once InferenceRuntime lands (Phase 5).</p></div></div>
</section>

<footer>Results describe releases that survived registry takedown. Strata are observational and defined from model inputs. Cell 4 is 100% npm; check <span class="mono">is_pypi</span> in the SHAP ranking. <span id="ciNote"></span></footer>
</div>
<script>
const D=__DATA__,$=I=>document.getElementById(I),F=(V,N=3)=>V==null?"—":V.toFixed(N),P=V=>V==null?2:Math.max(2,Math.min(100,(V-.5)/.5*100)).toFixed(1),CI=(C,N=3)=>C?`[${F(C[0],N)}, ${F(C[1],N)}]`:"";
const CELL={1:"Cell 1 (Broken Prov + Delta+)",2:"Cell 2 (Preserved Prov + Delta+)",3:"Cell 3 (Broken Prov + Delta-)",4:"Cell 4 (Preserved Prov + Delta-)"},S={M:0,V:"sel",R:"global",E:"ALL",T:.5,I:0};
const Tog=(C,El,Fn)=>{document.querySelectorAll("."+C).forEach(B=>B.classList.toggle("active",B==El));Fn()};
const Pick=I=>{S.M=I;S.V="sel";document.querySelectorAll(".md").forEach((B,J)=>B.classList.toggle("active",!J));Matrix();Chart()};

function Matrix(){$("mBody").innerHTML=D.matrix.map((R,I)=>{const X=I==S.M;return `<tr class="matrix-row ${X?"selected":""}" onclick="Pick(${I})"><td class="fw5 ${X?"c-stone":""}">${R.cell?'<span class="c-dim" style="margin-right:4px">&bull;</span>':""}${R.lbl}<span class="mono c-dim" style="display:block;font-size:10px;font-weight:400">${R.split}</span></td><td class="tr mono c-sub">${R.pk}</td><td class="tr mono fw5 c-blue">${F(R.auth)}</td><td class="tr mono fw5 c-amber">${F(R.delta)}</td><td class="tr mono fw6 c-green">${F(R.fusion)} <span class="c-dim" style="font-size:11px;font-weight:400">${CI(R.ci.fusion,2)}</span></td><td class="tr mono">${F(R.pr)}</td></tr>`}).join("")}

function Chart(){const R=D.matrix[S.M];
if(S.V=="sel"){$("cTitle").textContent=R.lbl;$("cSub").textContent=`${R.split} · Packages ${R.pk} · PR-AUC ${F(R.pr)}`;
$("chart").innerHTML=`<div style="display:flex;flex-direction:column;gap:.9rem">${[["Authority Only",R.auth,R.ci.auth,"var(--blue)"],["Capability Delta Only",R.delta,R.ci.delta,"var(--amber)"],["Joint Fusion",R.fusion,R.ci.fusion,"var(--green)"]].map(([L,V,C,K])=>{const A=C&&P(C[0]),B=C&&P(C[1]);return `<div><div style="display:flex;justify-content:space-between;font-size:.75rem;margin-bottom:.3rem"><span class="fw5">${L}</span><span class="mono"><strong style="color:${K}">${F(V)}</strong>${C?`<span class="c-dim" style="margin-left:6px">95% CI ${CI(C)}</span>`:""}</span></div><div class="track"><div class="bar" style="width:${P(V)}%;background:${K}"></div>${C?`<div class="ci-line" style="left:${A}%;width:${Math.max(.8,B-A).toFixed(1)}%"></div><div class="ci-cap" style="left:${A}%"></div><div class="ci-cap" style="left:${B}%"></div>`:""}</div></div>`}).join("")}<div style="display:flex;justify-content:space-between;font-size:11px;padding-top:2px" class="mono c-dim"><span>0.50 (Random)</span><span>0.75</span><span>1.00 (Ideal)</span></div></div>`;return}
$("cTitle").textContent="All 4 Causal Cells (Side-by-Side)";$("cSub").textContent="OOF 5-Fold ROC-AUC across provenance and delta partitions";
$("chart").innerHTML=`<div style="display:flex;flex-direction:column;gap:.8rem">${D.matrix.filter(C=>C.cell&&C.split=="OOF_5Fold").map(C=>`<div><div style="display:flex;justify-content:space-between;font-size:.75rem;margin-bottom:.25rem"><span class="fw5">${C.lbl}</span><span class="mono c-sub" style="font-size:11px"><span class="c-blue">${F(C.auth,2)}</span> / <span class="c-amber">${F(C.delta,2)}</span> / <strong class="c-green">${F(C.fusion)}</strong></span></div><div style="display:flex;flex-direction:column;gap:3px"><div style="height:6px;background:var(--bg);border-radius:2px"><div class="bar" style="width:${P(C.auth)}%;background:var(--blue)"></div></div><div style="height:6px;background:var(--bg);border-radius:2px"><div class="bar" style="width:${P(C.delta)}%;background:var(--amber)"></div></div><div style="height:8px;background:var(--bg);border-radius:2px"><div class="bar" style="width:${P(C.fusion)}%;background:var(--green)"></div></div></div></div>`).join("")}</div>`}

function Shap(){const A=[...D.shap].sort((a,b)=>b[S.R]-a[S.R]).slice(0,12),X=A[0][S.R],Sum=Fm=>A.filter(d=>d.family==Fm).reduce((a,d)=>a+d[S.R],0),U=Sum("Authority"),V=Sum("Delta"),T=U+V;
$("fam").textContent=`Authority Sum: ${F(U)} (${(U/T*100).toFixed(1)}%) · Capability Delta Sum: ${F(V)} (${(V/T*100).toFixed(1)}%)`;
$("shap").innerHTML=A.map(I=>{const Au=I.family=="Authority",K=Au?"var(--blue)":"var(--amber)",Tg=Au?"tag-b":"tag-a";
return `<div class="shap-row"><div style="display:flex;align-items:center;justify-content:space-between;gap:.5rem;min-width:0"><span class="mono trunc" style="font-size:.75rem">${I.feature}</span><span class="tag ${Tg}">${Au?"Authority":"Delta"}</span></div><div class="shap-bar"><div class="bar" style="width:${(I[S.R]/X*100).toFixed(1)}%;background:${K}"></div></div><div class="tr mono fw5" style="font-size:.75rem">${F(I[S.R])}</div></div>`}).join("")}

function Triage(){const L=D.triage.map((R,I)=>({...R,I})).filter(R=>(S.E=="ALL"||R.eco==S.E)&&(S.T==.85?R.fusion>=.85:R.fusion>=.5&&R.fusion<.85)),V=L.slice(0,12);
$("tCount").textContent=`${L.length.toLocaleString()} sample rows in band · showing ${V.length} · click a row to inspect`;
if(!V.length){$("tBody").innerHTML=`<tr><td colspan="7" style="padding:2rem 1rem;text-align:center" class="c-sub">No release transitions match the active ecosystem and threshold filters.</td></tr>`;return}
if(!V.some(R=>R.I==S.I))S.I=V[0].I;
$("tBody").innerHTML=V.map(R=>{const X=R.I==S.I,Q=R.fusion>=.85;return `<tr class="triage-row ${X?"selected":""}" onclick="S.I=${R.I};Triage()"><td><div class="mono fw5 ${X?"c-stone":""}">${R.pkg}</div><div class="mono c-dim" style="font-size:11px;margin-top:2px">${R.prev} &rarr; ${R.curr}</div></td><td class="mono c-sub">${R.eco}</td><td class="c-sub">Cell ${R.cell}</td><td class="tr mono c-blue">${F(R.auth)}</td><td class="tr mono c-amber">${F(R.delta)}</td><td class="tr mono fw6 ${Q?"c-red":""}">${F(R.fusion)}</td><td class="tr">${Q?`<span class="tag tag-r">Quarantine</span>`:`<span class="tag tag-a">Triage</span>`}</td></tr>`}).join("");
const R=D.triage[S.I],Q=R.fusion>=.85;
$("dPkg").textContent=R.pkg;$("dVer").textContent=`${R.prev} → ${R.curr} · ${R.eco} · ${CELL[R.cell]} · labelled ${R.lab?"malicious":"benign"}`;
$("dScore").textContent=F(R.fusion);$("dScore").className=`mono fw6 ${Q?"c-red":"c-amber"}`;
$("dRec").textContent=Q?`Quarantine & Pin ${R.prev}`:`Manual Code Review (${R.prev} → ${R.curr})`;
$("dTag").textContent=Q?"Quarantine (≥ 0.85)":"Triage (0.50–0.85)";$("dTag").className=`tag mono fw5 ${Q?"tag-r":"tag-a"}`;
$("dFeat").innerHTML=R.feats.length?R.feats.map(([N,Fm,V])=>`<div style="display:flex;justify-content:space-between;font-size:.75rem"><span class="mono"><i style="display:inline-block;width:7px;height:7px;border-radius:50%;margin-right:7px;background:${Fm=="Authority"?"var(--blue)":"var(--amber)"}"></i>${N}</span><span class="mono fw5 c-stone">${V}</span></div>`).join(""):`<p class="c-sub" style="font-size:.75rem">All 22 features are zero for this release.</p>`}

$("hSub").textContent=D.hSub;$("hPill").textContent=D.hPill;$("finding").textContent=D.finding;$("ciNote").textContent=D.ciNote;
$("kpis").innerHTML=D.kpi.map(K=>`<div class="card pad"><div style="display:flex;align-items:center;justify-content:space-between"><span class="fw5 c-sub" style="font-size:.8rem">${K.lbl}</span><span style="width:10px;height:10px;border-radius:50%;background:${K.clr}"></span></div><div style="margin-top:.75rem;display:flex;align-items:baseline;gap:.65rem"><span class="mono fw6" style="font-size:1.95rem;line-height:1.1">${K.val}</span><span class="mono" style="font-size:.78rem;color:${K.sc}">${K.sub}</span></div><p class="c-sub" style="margin-top:.6rem;font-size:.78rem">${K.desc}</p></div>`).join("");
$("eco").innerHTML=["ALL",...D.ecos].map(E=>`<button type="button" class="pill-btn eco-btn ${E=="ALL"?"active":""}" onclick="S.E='${E}';Tog('eco-btn',this,Triage)">${E=="ALL"?"All":E}</button>`).join("");
const Fit=()=>{try{if(window.frameElement)window.frameElement.style.height=document.documentElement.scrollHeight+"px"}catch(e){}};
Matrix();Chart();Shap();Triage();Fit();new ResizeObserver(Fit).observe(document.body);
</script></body></html>"""


# ------- CachedResources ------- #
@streamlit.cache_data(show_spinner=False)
def _LoadPayload(FMET: str, FSHAP: str, FOOF: str, FCOR: str, AUTH: tuple, DELTA: tuple) -> str:
    MET, SHAP, KEY = polars.read_csv(FMET), polars.read_csv(FSHAP), ["package", "version_before", "version_after"]
    OOF = polars.read_parquet(FOOF, columns=["ecosystem", *KEY, "prov_int", "delta_int", "p_auth", "p_delta", "p_fusion", "label"]).sort("p_fusion", descending=True)
    TOP = polars.concat([OOF.filter(polars.col("p_fusion") >= 0.85).head(150), OOF.filter((polars.col("p_fusion") >= 0.50) & (polars.col("p_fusion") < 0.85)).head(150)]).join(polars.read_parquet(FCOR, columns=KEY + list(AUTH + DELTA)), on=KEY, how="left", maintain_order="left")
    N, PK = polars.scan_parquet(FCOR).select(polars.len(), polars.col("pkg_group").n_unique()).collect().row(0)
    CI = lambda R, K: [R[LO], R[HI]] if R.get(LO := f"{K}_ci_lo") is not None and R.get(HI := f"{K}_ci_hi") is not None else None
    ROWS = list(MET.iter_rows(named=True))
    G, H = next(R for R in ROWS if R["split"] == "OOF_5Fold" and "Global" in R["stratum"]), next((R for R in ROWS if R["split"] != "OOF_5Fold" and "Global" in R["stratum"]), None)
    C4, HASCI = next((R for R in ROWS if R["split"] == "OOF_5Fold" and "Cell 4" in R["stratum"]), None), "fusion_ci_lo" in MET.columns
    CIS, BEST = (lambda R, K: f"95% CI [{R[K + '_ci_lo']:.3f}, {R[K + '_ci_hi']:.3f}]" if CI(R, K) else ""), max(G["auth_auc"], G["delta_auc"])
    return orjson.dumps({
        "hSub": f"Comparative evaluation of Release Authority and Capability Delta signals across {N:,} npm and PyPI release transitions",
        "hPill": f"{N:,} Release Pairs · {PK:,} Packages · 7-Fold Package-Disjoint Split",
        "kpi": [
            {"lbl": "Auth-Only ROC-AUC", "clr": "#3B82F6", "val": f'{G["auth_auc"]:.3f}', "sub": CIS(G, "auth"), "sc": "#6B7280", "desc": f"{len(AUTH)} release-authority features"},
            {"lbl": "Delta-Only ROC-AUC", "clr": "#F59E0B", "val": f'{G["delta_auc"]:.3f}', "sub": CIS(G, "delta"), "sc": "#6B7280", "desc": f"{len(DELTA)} capability-delta features"},
            {"lbl": "Joint Fusion ROC-AUC", "clr": "#10B981", "val": f'{G["fusion_auc"]:.3f}', "sub": f'+{G["fusion_auc"] - G["auth_auc"]:.3f} over Auth-Only', "sc": "#10B981", "desc": f'{H["fusion_auc"]:.3f} on Held-Out Test split' if H else "No held-out row"},
            {"lbl": "Joint Fusion PR-AUC", "clr": "#10B981", "val": f'{G["fusion_pr_auc"]:.3f}', "sub": f'{G["fusion_pr_auc"] / G["pkg_prior"]:.1f}× lift', "sc": "#E7E2D8", "desc": f'vs. {G["pkg_prior"]:.3f} package base rate'}],
        "matrix": [{"lbl": re.sub(r"^(?:Exploratory\s+|Stratum \d+:\s+)", "", R["stratum"]), "split": R["split"], "pk": f'{R["n_pos_Packages"]:,} / {R["n_pos_Packages"] + R["n_neg_Packages"]:,}', "auth": R["auth_auc"], "delta": R["delta_auc"], "fusion": R["fusion_auc"], "pr": R["fusion_pr_auc"], "cell": "Cell" in R["stratum"], "ci": {K: CI(R, K) for K in ("auth", "delta", "fusion")}} for R in ROWS],
        "shap": [{"feature": R["feature"], "family": R["family"], "global": R["mean_abs_shap_global"], "broken": R["mean_abs_shap_broken_prov"], "preserved": R["mean_abs_shap_preserved_prov"]} for R in SHAP.iter_rows(named=True)],
        "triage": [{"pkg": R["package"], "prev": R["version_before"], "curr": R["version_after"], "eco": R["ecosystem"], "cell": ((0, 1), (1, 1), (0, 0), (1, 0)).index((R["prov_int"], R["delta_int"])) + 1, "auth": R["p_auth"], "delta": R["p_delta"], "fusion": R["p_fusion"], "lab": R["label"], "feats": [[C, "Authority" if C in AUTH else "Delta", round(float(R[C]), 4)] for C in AUTH + DELTA if R.get(C)]} for R in TOP.iter_rows(named=True)],
        "ecos": sorted(OOF["ecosystem"].unique().to_list()),
        "finding": f'Joint Fusion reaches {G["fusion_auc"]:.3f} OOF ROC-AUC, {G["fusion_auc"] - BEST:.3f} above the best single family ({BEST:.3f}).' + (f' In Cell 4 (preserved provenance, no capability delta) it attenuates to {C4["fusion_auc"]:.3f}.' if C4 else "") + " Strata are exploratory.",
        "ciNote": "" if HASCI else "Point estimates only: no confidence intervals are computed by Falsify().",
    }, option=orjson.OPT_SERIALIZE_NUMPY).decode().replace("</", "<\\/")


@streamlit.cache_resource(show_spinner=False)
def _GetRuntime() -> tuple[ArchiveGuard, DeltaExtractor, AuthorityExtractor, InferenceRuntime]: return ArchiveGuard(), DeltaExtractor(), AuthorityExtractor(), InferenceRuntime()


# ------- Dashboard ------- #
class Dashboard:
    __slots__ = ("_C",)

    def __init__(self) -> None: self._C = Configuration

    def Run(self) -> None:
        streamlit.set_page_config(page_title="CASDE — Supply-Chain Release Signal Audit", layout="wide")
        streamlit.markdown(_CSS, unsafe_allow_html=True)
        ARTS, EX = self._C["FS"]["Artifacts"], self._C["Extractors"]
        if not all(pathlib.Path(ARTS[K]).exists() for K in ("FalsificationReport", "ShapImportance", "OOF_Predictions", "FinalCorpus")):
            streamlit.error("Phase 1 artifacts missing in Data/Artifacts/. Run `uv run python -m Modules.Audit` first."); streamlit.stop()
        streamlit.iframe(_PAGE.replace("__DATA__", _LoadPayload(ARTS["FalsificationReport"], ARTS["ShapImportance"], ARTS["OOF_Predictions"], ARTS["FinalCorpus"], EX["AuthCols"], EX["DeltaCols"])), height=2750)

        # ------- Audit a Release Pair  ------- #
        streamlit.markdown('<hr class="orule"><div class="eyebrow">04 · Audit a Release Pair</div><div class="stitle">Direct Static Inspection & Causal Scoring (Phases 2–5 Pipeline)</div><div class="ssub">Invokes ArchiveGuard.Read, DeltaExtractor.Extract, AuthorityExtractor.Extract, and InferenceRuntime.ScoreAndExplain.</div>', unsafe_allow_html=True)
        GUARD, DEXT, AEXT, INF = _GetRuntime()
        PROBES = (
            ("Phase 2 · ArchiveGuard", lambda: GUARD.Read(b"", "npm")),
            ("Phase 3 · DeltaExtractor", lambda: DEXT.Extract({}, {}, {"ecosystem": "npm"})),
            ("Phase 4 · AuthorityExtractor", lambda: AEXT.Extract({})),
            ("Phase 5 · InferenceRuntime", lambda: INF.ScoreAndExplain({})),
        )
        BADGES, PENDING = [], []
        for LBL, FN in PROBES:
            try: FN(); OK = True
            except NotImplementedError: OK = False; PENDING.append(LBL)
            except Exception: OK = True
            CLR = "#10B981" if OK else "#6B7280"
            BADGES.append(f'<span style="display:inline-block;font-family:\'JetBrains Mono\',Consolas,monospace;font-size:.72rem;padding:3px 9px;border-radius:4px;border:1px solid #232730;background:#13161C;color:{CLR};margin:0 6px 12px 0">{LBL}: {"Ready" if OK else "Stub"}</span>')
        streamlit.markdown("".join(BADGES), unsafe_allow_html=True)

        U1, U2, U3 = streamlit.columns([1.0, 1.0, 1.3])
        PREV, CURR = U1.file_uploader("Previous Release Archive (v_{n-1})", type=["tgz", "gz", "whl", "zip"]), U2.file_uploader("Current Release Archive (v_n)", type=["tgz", "gz", "whl", "zip"])
        RAW = U3.text_area("Normalized Registry Metadata JSON", value='{"ecosystem": "npm", "package": "example-pkg", "version_before": "1.0.0", "version_after": "1.0.1"}', height=105)
        if not streamlit.button("Run Causal Release Audit", type="primary"): return
        if PENDING: streamlit.info(f"Awaiting implementation for: **{', '.join(PENDING)}**. Upload and scoring activate automatically as each stub is filled."); return
        if PREV is None or CURR is None: streamlit.warning("Upload both `v_{n-1}` and `v_n` archives to run an audit."); return
        try:
            ECO = str((META := orjson.loads(RAW)).get("ecosystem", ""))
            DVAL, AVAL = DEXT.Extract(GUARD.Read(PREV.getvalue(), ECO), GUARD.Read(CURR.getvalue(), ECO), META), AEXT.Extract(META)
            SCORE, STRAT, SHAPV = INF.ScoreAndExplain({K: float(V) for K, V in AVAL.items()} | {K: (math.log1p(V) if K in EX["DeltaCols"][:6] else float(V)) for K, V in DVAL.items()})
            R1, R2, R3 = streamlit.columns(3)
            R1.metric("Calibrated Risk Score", f"{SCORE:.3f}")
            R2.metric("Causal Stratum", STRAT)
            R3.metric("Policy Decision", "QUARANTINE" if SCORE >= 0.85 else ("TRIAGE" if SCORE >= 0.50 else "PASS"))
            streamlit.dataframe(polars.DataFrame(list(SHAPV.items()), schema=("Feature", "SHAP Log-Odds"), orient="row").sort(polars.col("SHAP Log-Odds").abs(), descending=True), width="stretch", hide_index=True)
        except Exception as E: streamlit.error(f"Audit failed: {E}")


if __name__ == "__main__": Dashboard().Run()
