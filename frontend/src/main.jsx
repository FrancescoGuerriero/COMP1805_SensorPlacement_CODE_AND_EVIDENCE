import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { AreaChart, Area, LineChart, Line, BarChart, Bar, CartesianGrid, XAxis, YAxis, Tooltip, ResponsiveContainer, Legend } from 'recharts';
import { Activity, AlertTriangle, ArrowRight, BookOpen, CheckCircle2, ChevronDown, CircleHelp, Cpu, Database, Download, FlaskConical, GitBranch, Layers, Network, Play, RefreshCcw, Shield, SlidersHorizontal, TrendingUp, X } from 'lucide-react';
import './style.css';

async function api(path, options) {
  const r = await fetch('/api' + path, options);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.detail?.[0]?.msg || (typeof data.detail === 'string' ? data.detail : 'Request failed (' + r.status + ')'));
  return data;
}
const toNum = n => Number(n || 0);
const pct = n => (100 * toNum(n)).toFixed(2) + '%';
const compact = n => Number(n || 0).toLocaleString('en-GB');
const tit = str => String(str).replaceAll('_',' ').replace(/([a-z])([A-Z])/g,'$1 $2');
const VIEWS = [
  { id:'overview', label:'Overview', icon: Layers },
  { id:'topology', label:'Topology explorer', icon: Network },
  { id:'placement', label:'Placement lab', icon: Cpu },
  { id:'experiments', label:'Experiment explorer', icon: FlaskConical },
  { id:'robustness', label:'Robustness & OOD', icon: Shield },
  { id:'ids', label:'IDS evidence', icon: Activity },
  { id:'about', label:'Validity & methods', icon: BookOpen }
];
const FIGURES = [
  {stage:'E19_multiobjective', name:'pareto_hypervolume.png', title:'E19 · Pareto hypervolume'},
  {stage:'E24_distributionally_robust', name:'distributional_sensitivity.png', title:'E24 · Robustness sensitivity'},
  {stage:'E25_out_of_distribution', name:'ood_generalisation.png', title:'E25 · Held-out topology generalisation'},
  {stage:'E20_topology_disruption', name:'adaptive_recovery.png', title:'E20 · Adaptive recovery'},
  {stage:'E21_partition_cascades', name:'partition_recovery.png', title:'E21 · Partition recovery'}
];
function useFetch(path) {
  const [data,setData] = useState(null), [error,setError] = useState('');
  useEffect(() => { let active = true; setError(''); api(path).then(d => active && setData(d)).catch(e => active && setError(e.message)); return () => { active = false; }; },[path]);
  return {data,error};
}
function Status({children,tone='neutral'}) { return <span className={'status '+tone}><span className="statusdot"/>{children}</span> }
function Card({title,aside,children,className=''}) {return <section className={'panel '+className}><div className="panelhead"><h3>{title}</h3>{aside}</div>{children}</section>}
function Empty({error}) {return <div className="empty"><AlertTriangle size={21}/>{error || 'Loading saved research evidence…'}<p>Start the local FastAPI server if this does not load.</p></div>}
function Stat({label,value,foot,icon:Icon}) {return <div className="stat"><div className="statrow"><span>{label}</span>{Icon&&<Icon size={18}/>}</div><strong>{value ?? '—'}</strong><small>{foot}</small></div>}
function SectionTitle({eyebrow,title,subtitle}) {return <div className="sectiontitle"><div><span className="eyebrow">{eyebrow}</span><h1>{title}</h1><p>{subtitle}</p></div></div>}
function DataTable({rows,limit=15}) {
 if (!rows?.length) return <div className="empty">No archived rows found for this dataset.</div>;
 const keys=Object.keys(rows[0]); return <div className="tablewrap"><table><thead><tr>{keys.map(k=><th key={k}>{tit(k)}</th>)}</tr></thead><tbody>{rows.slice(0,limit).map((r,i)=><tr key={i}>{keys.map(k=><td key={k}>{r[k]}</td>)}</tr>)}</tbody></table></div>
}
function TopologyGraph({topo,sensors=[],entry=[],target=[],onNode}) {
 const positions=useMemo(()=>{
  if(!topo?.nodes?.length)return {};
  const ns=topo.nodes;
  const geographic=ns.every(n=>Number.isFinite(Number(n.lon))&&Number.isFinite(Number(n.lat))&&n.lon!==null&&n.lat!==null);
  const out={};
  if(geographic){
   const xs=ns.map(n=>Number(n.lon)),ys=ns.map(n=>Number(n.lat));
   const xmin=Math.min(...xs),xmax=Math.max(...xs),ymin=Math.min(...ys),ymax=Math.max(...ys);
   ns.forEach(n=>{out[n.id]={x:55+(Number(n.lon)-xmin)/(xmax-xmin||1)*790,y:385-(Number(n.lat)-ymin)/(ymax-ymin||1)*325}});
  }else{
   ns.forEach((n,i)=>{const a=2*Math.PI*i/ns.length-Math.PI/2;const radius=Math.min(310,175+Math.floor(i/17)*35);out[n.id]={x:450+Math.cos(a)*radius,y:215+Math.sin(a)*radius*.75}});
  }
  return out;
 },[topo]);
 if(!topo)return <Empty/>;
 const role=id=>sensors.includes(id)?'sensor':entry.includes(id)?'entry':target.includes(id)?'target':'default';
 return <div className="graphbox"><svg viewBox="0 0 900 435" role="img" aria-label={'Network graph: '+topo.id} className="networksvg">
    <defs><pattern id="netgrid" width="32" height="32" patternUnits="userSpaceOnUse"><path d="M32 0H0V32" stroke="#203148" strokeWidth=".75" fill="none"/></pattern><filter id="glow"><feGaussianBlur stdDeviation="3"/></filter></defs>
    <rect width="900" height="435" fill="url(#netgrid)" rx="12"/>
    {topo.edges.map((e,i)=>{const a=positions[e.source],b=positions[e.target];return a&&b?<line key={i} x1={a.x} y1={a.y} x2={b.x} y2={b.y} stroke="#42607a" strokeOpacity=".65" strokeWidth="1.7"/>:null})}
    {topo.nodes.map(n=>{const p=positions[n.id]||{x:0,y:0};const r=role(n.id);return <g key={n.id} className={'graphnode '+r} onClick={()=>onNode?.(n.id)} tabIndex={onNode?0:undefined} onKeyDown={e=>{if((e.key==='Enter'||e.key===' ')&&onNode){e.preventDefault();onNode(n.id)}}} role={onNode?'button':undefined} aria-label={n.label+' '+r}>
      {r!=='default'&&<circle cx={p.x} cy={p.y} r="17" fill={r==='sensor'?'#35d6bd':r==='entry'?'#f0b06b':'#8d9aff'} opacity=".13"/>}
      <circle cx={p.x} cy={p.y} r={r==='sensor'?9:6.5} fill={r==='sensor'?'#44e1c2':r==='entry'?'#f6a959':r==='target'?'#9c9eff':'#213a53'} stroke={r==='default'?'#73a5bd':'#ecf9ff'} strokeWidth={r==='default'?1.6:2}/>
      <text x={p.x} y={p.y-14} textAnchor="middle" fill="#c8d9e9" fontSize="10.5">{n.label.length>17?n.label.slice(0,16)+'…':n.label}</text>
    </g>})}
   </svg>
   <div className="legend"><span><i className="legenddot cyan"/>Selected sensor</span><span><i className="legenddot amber"/>Entry</span><span><i className="legenddot lavender"/>Target</span><span><i className="legenddot grey"/>Other node</span></div>
 </div>
}
function Figure({item}){return <div className="figure"><img loading="lazy" alt={item.title} src={'/api/figures/'+item.stage+'/'+item.name}/><p>{item.title} <span>Archived figure</span></p></div>}
function Overview({topologies}) {
 const {data,error}=useFetch('/overview');const {data:e25}=useFetch('/evidence/e25');
 if(error)return <Empty error={error}/>;
 return <div className="page"><SectionTitle eyebrow="RESEARCH CONTROL CENTER" title="Sensor placement, made visible" subtitle="Explore archived E01–E25 research and run constrained, reproducible simulations. Research evidence is distinct from live IDS performance."/>
 <div className="stats"><Stat label="Historical topologies" value={data?.topology_count} foot="Graph structures, not live networks" icon={Network}/><Stat label="Saved result groups" value={data?.result_directories} foot="Archived experiment directories" icon={Database}/><Stat label="E25 recorded runs" value={data?.saved_e25?.run_count} foot="Across three new topologies" icon={Activity}/><Stat label="E25 scenario calculations" value={compact(data?.saved_e25?.optimisation_scenario_calls)} foot="Raw objective scenario calls" icon={Cpu}/></div>
 <div className="twocol"><Card title="Project research scope" aside={<Status tone="good">E01–E25 archived</Status>}><div className="timeline">{[['E01–E06','Foundations','Baseline, GA and binary PSO placement'],['E07–E18','Empirical checks','Larger graphs, measured overlay and IDS metrics'],['E19–E22','Robust decisions','Pareto trade-offs, disruptions and risk'],['E23–E25','Generalisation','Minimax, distributional robustness and new networks']].map(([n,t,d])=><div className="timelineitem" key={n}><span className="timelinebadge">{n}</span><div><b>{t}</b><p>{d}</p></div></div>)}</div></Card>
 <Card title="Research validity" aside={<AlertTriangle size={18} color="#eeb77f"/>}><div className="notice"><b>Not a deployed intrusion-detection system</b><p>Topologies are historically sourced. Routes, threats and failure scenarios are simulated, while CIC-IDS2017 classification and localhost observations are separate empirical investigations.</p></div><div className="minilist">{(data?.limitations||[]).map((l,i)=><div key={i}><CheckCircle2 size={15}/>{l}</div>)}</div></Card></div>
 <Card title="Key experimental visualisations" aside={<span className="hint">Actual saved PNG evidence</span>}><div className="figuregrid">{FIGURES.slice(0,3).map(f=><Figure key={f.name} item={f}/>)}</div></Card>
 </div>
}
function TopologyExplorer({topologies}) {
 const [id,setId]=useState('Abilene_derived');const {data,error}=useFetch('/topologies/'+id);const [picked,setPicked]=useState([]);
 useEffect(()=>{setPicked([])},[id]);
 return <div className="page"><SectionTitle eyebrow="TOPOLOGY EXPLORER" title="Historical networks, interactive structure" subtitle="Select a network to inspect nodes and links. Node clicks identify graph locations, not real deployed sensors."/><div className="toolbar"><label>Topology<select value={id} onChange={e=>setId(e.target.value)}>{topologies.map(t=><option key={t.id} value={t.id}>{t.name} · {t.nodes} nodes</option>)}</select></label><Status>Historical connectivity</Status></div>
 <div className="twocol wideleft"><Card title={data?.metadata?.name||id} aside={<span className="hint">Click nodes to select</span>}>{error?<Empty error={error}/>:<TopologyGraph topo={data} sensors={picked} onNode={n=>setPicked(p=>p.includes(n)?p.filter(x=>x!==n):[...p,n])}/>}</Card><Card title="Network details"><div className="details"><div><span>Nodes</span><b>{data?.nodes?.length??'—'}</b></div><div><span>Undirected links</span><b>{data?.edges?.length??'—'}</b></div><div><span>Selected locations</span><b>{picked.length}</b></div></div><p className="subhead">Selected nodes</p><div className="chipline">{picked.length?picked.map(id=><button className="chip" key={id} onClick={()=>setPicked(p=>p.filter(n=>n!==id))}>{data?.nodes?.find(n=>n.id===id)?.label||id}<X size={12}/></button>):<span className="muted">Click nodes in the graph to inspect.</span>}</div><div className="notice subtle"><b>Evidence boundary</b><p>This graph records historical connectivity only. Selection here is visual exploration; use the Placement Lab for weighted simulated coverage.</p></div></Card></div>
 </div>
}
function PlacementLab({topologies}) {
 const [id,setId]=useState('Abilene_derived');const {data:topo,error:te}=useFetch('/topologies/'+id);
 const [algorithm,setAlgorithm]=useState('ga'),[budget,setBudget]=useState(2),[evaluations,setEvaluations]=useState(100),[population,setPopulation]=useState(12),[seed,setSeed]=useState(1805),[entries,setEntries]=useState([]),[targets,setTargets]=useState([]),[result,setResult]=useState(null),[busy,setBusy]=useState(false),[err,setErr]=useState('');
 useEffect(()=>{if(!topo?.nodes?.length)return;setEntries([topo.nodes[0].id]);setTargets([topo.nodes[Math.min(2,topo.nodes.length-1)].id]);setResult(null)},[topo]);
 const run=async()=>{setBusy(true);setErr('');setResult(null);try{setResult(await api('/placement/run',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({topology:id,algorithm,entries,targets,sensor_budget:+budget,evaluations:+evaluations,population:+population,seed:+seed,max_paths_per_pair:6})}))}catch(e){setErr(e.message)}finally{setBusy(false)}};
 const changes=useMemo(()=>result?.history?.map(h=>({evaluation:h.evaluation,coverage:Number(h.best_coverage)*100}))||[],[result]);
 return <div className="page"><SectionTitle eyebrow="LIVE SIMULATION" title="Placement laboratory" subtitle="Run existing Python GA, BPSO and baseline algorithms with explicit budgets and deterministic seeds. Results are new simulations, not archived experimental claims."/>
 <div className="twocol wideleft"><Card title="Sensor placement graph" aside={result?<Status tone="good">New simulation</Status>:<Status>Ready to configure</Status>}>{te?<Empty error={te}/>:<TopologyGraph topo={topo} entry={entries} target={targets} sensors={result?.sensors||[]}/>}<p className="graphnote">Node positions represent graph coordinates or a schematic layout, not monitored attack traffic.</p></Card>
 <Card title="Run configuration"><div className="fields"><label>Topology<select value={id} onChange={e=>setId(e.target.value)}>{topologies.map(t=><option value={t.id} key={t.id}>{t.name}</option>)}</select></label><label>Algorithm<select value={algorithm} onChange={e=>setAlgorithm(e.target.value)}>{[['ga','Genetic Algorithm'],['bpso','Binary PSO'],['greedy','Greedy'],['degree','Degree-based'],['random','Random search'],['exact','Exact (small only)']].map(([v,l])=><option key={v} value={v}>{l}</option>)}</select></label>
 <label>Entry node<select value={entries[0]||''} onChange={e=>setEntries([e.target.value])}>{topo?.nodes?.filter(n=>!targets.includes(n.id)).map(n=><option key={n.id} value={n.id}>{n.label}</option>)}</select></label>
 <label>Target node<select value={targets[0]||''} onChange={e=>setTargets([e.target.value])}>{topo?.nodes?.filter(n=>!entries.includes(n.id)).map(n=><option key={n.id} value={n.id}>{n.label}</option>)}</select></label>
 <div className="fieldpair"><label>Sensor budget<input type="number" min="1" max="8" value={budget} onChange={e=>setBudget(e.target.value)}/></label><label>Random seed<input type="number" min="0" max="2147483647" value={seed} onChange={e=>setSeed(e.target.value)}/></label></div>
 <div className="fieldpair"><label>Evaluation budget<input type="number" min="20" max="1200" value={evaluations} onChange={e=>setEvaluations(e.target.value)}/></label><label>Population / swarm<input type="number" min="4" max="40" value={population} onChange={e=>setPopulation(e.target.value)}/></label></div>
 <button className="primary" disabled={busy||!entries.length||!targets.length} onClick={run}>{busy?<RefreshCcw className="spin" size={17}/>:<Play size={17}/>} {busy?'Running Python optimiser…':'Run placement'} <ArrowRight size={16}/></button>{err&&<div className="alert">{err}</div>}</div></Card></div>
 {result&&<div className="resultsection"><div className="stats"><Stat label="Weighted simulated coverage" value={pct(result.coverage)} foot="Not detection accuracy" icon={TrendingUp}/><Stat label="Selected sensors" value={result.sensors.length} foot={result.sensors.map(n=>topo?.nodes?.find(x=>x.id===n)?.label||n).join(', ')} icon={Network}/><Stat label="Objective evaluations" value={result.evaluations} foot="Algorithm-specific count" icon={Cpu}/><Stat label="Observed simulated paths" value={result.scenario.covered_paths+'/'+result.scenario.paths} foot="Path count; weights differ" icon={GitBranch}/></div><Card title="Optimisation convergence" aside={<Status tone="good">New simulation · seed {result.seed??'N/A'}</Status>}>{changes.length?<div className="chart"><ResponsiveContainer width="100%" height={260}><AreaChart data={changes}><CartesianGrid stroke="#223951" strokeDasharray="4 4"/><XAxis dataKey="evaluation" stroke="#7791a8" tick={{fontSize:11}}/><YAxis stroke="#7791a8" domain={[0,100]} unit="%" tick={{fontSize:11}}/><Tooltip formatter={v=>Number(v).toFixed(2)+'%'}/><Area dataKey="coverage" stroke="#4de1c4" fill="#17554f" strokeWidth={2} dot={false}/></AreaChart></ResponsiveContainer></div>:<p className="muted">This baseline returns a final placement without a per-evaluation convergence trace.</p>}<div className="notice subtle">{result.notice}</div></Card></div>}
 </div>
}
function Experiments(){const [dataset,setDataset]=useState('e19');const [limit,setLimit]=useState(20);const {data,error}=useFetch('/evidence/'+dataset+'?limit='+limit);
 return <div className="page"><SectionTitle eyebrow="ARCHIVED RESEARCH" title="Experiment explorer" subtitle="Inspect real CSV tables and corresponding figures for the saved E01–E25 evidence. No reruns are triggered by browsing."/><div className="toolbar"><label>Evidence table<select value={dataset} onChange={e=>setDataset(e.target.value)}>{[['e19','E19 · Multi-objective'],['e23','E23 · Minimax probability'],['e24','E24 · Distributional robustness'],['e25','E25 · Out-of-distribution'],['ids','E16 · IDS classifications']].map(([a,b])=><option key={a} value={a}>{b}</option>)}</select></label><label>Rows<select value={limit} onChange={e=>setLimit(+e.target.value)}>{[20,100,300,1000].map(n=><option key={n}>{n}</option>)}</select></label><Status tone="good">Archived evidence</Status></div>
 <Card title={data?.source||'Saved experiment summary'} aside={<span className="hint">{data?.rows?.length||0} rows loaded</span>}>{error?<Empty error={error}/>:<DataTable rows={data?.rows} limit={limit}/>}</Card>
 <Card title="Archived figures"><div className="figuregrid">{FIGURES.map(f=><Figure key={f.name} item={f}/>)}</div></Card></div>
}
function Robustness(){const {data,error}=useFetch('/evidence/e25?limit=200');const {data:e19}=useFetch('/evidence/e19?limit=100');
 const rows=(data?.rows||[]).filter(r=>r.metric==='test_minimum').map(r=>({topology:r.topology,method:r.method,mean:toNum(r.mean)*100,sd:toNum(r.sd)*100}));
 const methods=['GA_r0','GA_r1','BPSO_r1','random_r1','GA_nominal_costmatched'];
 const compare=useMemo(()=>['Nsfnet','Canerie','Janetbackbone'].map(t=>{const out={topology:t};rows.filter(r=>r.topology===t).forEach(r=>out[r.method]=r.mean);return out}),[data]);
 return <div className="page"><SectionTitle eyebrow="UNCERTAINTY & GENERALISATION" title="Robustness is conditional" subtitle="Compare saved worst-held-out coverage across three new topology structures. Costs and scenario assumptions affect conclusions."/><div className="twocol"><Card title="E25 · Worst held-out scenario coverage" aside={<Status tone="good">Archived runs</Status>}>{error?<Empty error={error}/>:<div className="chart"><ResponsiveContainer width="100%" height={320}><BarChart data={compare} margin={{left:0,right:8}}><CartesianGrid stroke="#223951" strokeDasharray="4 4"/><XAxis dataKey="topology" stroke="#8da6bd" tick={{fontSize:11}}/><YAxis domain={[0,100]} stroke="#8da6bd" unit="%" tick={{fontSize:11}}/><Tooltip formatter={v=>Number(v).toFixed(2)+'%'}/><Legend wrapperStyle={{fontSize:10}}/>{methods.map((m,i)=><Bar key={m} dataKey={m} fill={['#4de1c4','#80a4ff','#d49aee','#e6ab70','#7bb6ce'][i]} maxBarSize={24}/>)}</BarChart></ResponsiveContainer></div>}</Card>
 <Card title="How to interpret the comparison"><div className="notice"><b>Do not overclaim</b><p>In the E25 protocol, a robust objective may outperform a naive baseline yet underperform the cost-matched nominal GA. Differences cannot be interpreted as proof of real intrusion resilience.</p></div><div className="details"><div><span>Topologies</span><b>3</b></div><div><span>Recorded stochastic runs</span><b>225</b></div><div><span>Scenario calculations</span><b>135,000</b></div></div><p className="subhead">Comparison protocol</p><p className="muted">Six development scenarios and eight distinct held-out scenarios per topology; 15 seeds per method. Archived summaries report average performance across stochastic runs.</p></Card></div>
 <Card title="E19 · Pareto hypervolume, 400 evaluations" aside={<Status>Exact-front reference</Status>}><div className="chart"><ResponsiveContainer width="100%" height={245}><BarChart data={(e19?.rows||[]).filter(r=>Number(r.budget)===400&&r.topology==='Geant2012').map(r=>({method:r.algorithm,hypervolume:Number(r.mean_hv_ratio)*100}))}><CartesianGrid stroke="#223951" strokeDasharray="4 4"/><XAxis dataKey="method" stroke="#8da6bd"/><YAxis domain={[0,100]} unit="%" stroke="#8da6bd"/><Tooltip formatter={v=>Number(v).toFixed(2)+'%'}/><Bar dataKey="hypervolume" fill="#4de1c4" maxBarSize={72}/></BarChart></ResponsiveContainer></div></Card>
 <Card title="Saved research graphics"><div className="figuregrid">{FIGURES.slice(1).map(f=><Figure key={f.name} item={f}/>)}</div></Card>
 </div>
}
function IDS(){const {data,error}=useFetch('/evidence/ids');const rows=(data?.rows||[]).map(r=>({name:r.partition,recall:Number(r.attack_recall)*100,f1:Number(r.f1)*100,precision:Number(r.precision)*100,fpr:Number(r.false_positive_rate)*100,observations:r.observations}));
 return <div className="page"><SectionTitle eyebrow="SEPARATE EMPIRICAL VALIDATION" title="Visibility is not detection" subtitle="E16 CIC-IDS2017 classification metrics are separate from graph placement coverage, and should never be treated as interchangeable."/><div className="stats"><Stat label="Friday attack recall" value={rows[1]?rows[1].recall.toFixed(2)+'%':'—'} foot="Supervised IDS, Friday final test" icon={Activity}/><Stat label="Friday F1" value={rows[1]?rows[1].f1.toFixed(2)+'%':'—'} foot="Classifier, not topology coverage" icon={TrendingUp}/><Stat label="Friday false-positive rate" value={rows[1]?rows[1].fpr.toFixed(2)+'%':'—'} foot="Archived E16 metric" icon={AlertTriangle}/><Stat label="Friday flows" value={rows[1]?compact(rows[1].observations):'—'} foot="Original labelled flow evaluation" icon={Database}/></div>
 <Card title="E16 · Partition-specific classification metrics" aside={<Status tone="good">Archived CSV</Status>}>{error?<Empty error={error}/>:<div className="chart"><ResponsiveContainer width="100%" height={285}><BarChart data={rows}><CartesianGrid stroke="#223951" strokeDasharray="4 4"/><XAxis dataKey="name" stroke="#8da6bd" tick={{fontSize:11}}/><YAxis domain={[0,100]} unit="%" stroke="#8da6bd"/><Tooltip formatter={v=>Number(v).toFixed(2)+'%'}/><Legend/><Bar dataKey="recall" fill="#4de1c4"/><Bar dataKey="f1" fill="#80a4ff"/><Bar dataKey="precision" fill="#e6ab70"/></BarChart></ResponsiveContainer></div>}</Card>
 <Card title="Original metrics"><DataTable rows={data?.rows}/></Card><div className="notice"><b>Dataset and methodology</b><p>The CIC-IDS2017 original flow CSVs are excluded from public GitHub. Download them from the official publisher and maintain day-separated evaluation. Classification does not validate flow-to-sensor mapping on an actual network.</p><a href="https://www.unb.ca/cic/datasets/ids-2017.html" target="_blank" rel="noopener noreferrer">Official CIC-IDS2017 dataset <ArrowRight size={15}/></a></div>
 </div>
}
function About(){return <div className="page"><SectionTitle eyebrow="METHODOLOGY & LIMITATIONS" title="What the evidence establishes" subtitle="Explicit research boundaries improve reproducibility and prevent deployment claims unsupported by the archived results."/>
 <div className="twocol"><Card title="Supported by this project"><div className="minilist">{['Historically sourced network connectivity','GA, BPSO and deterministic algorithm comparisons','Reproducible simulated weighted path coverage','Recorded failure sensitivity and robust optimisation','Separate CIC-IDS2017 classifier evaluation','Measured localhost TCP relay/alert behaviour'].map(s=><div key={s}><CheckCircle2 size={16}/>{s}</div>)}</div></Card><Card title="Not established by this evidence"><div className="minilist warning">{['Live provider-network intrusion detection','Historical attack-route reconstruction','Observed real-world sensor locations','Flow-to-topology packet capture validation','Measured provider outage probabilities','Universal superiority of evolutionary methods'].map(s=><div key={s}><AlertTriangle size={16}/>{s}</div>)}</div></Card></div>
 <Card title="E26–E28 · Implementation available, empirical evidence pending"><div className="futuregrid">{[['E26','Packet visibility audit','PCAP/TShark analysis tool implemented. External captures and independently verified routes still required.'],['E27','Linked IDS metrics','Detection metrics code implemented. Verified IDS alerts and event mapping still required.'],['E28','Outage calibration','Chronological failure-frequency validation implemented. External outage observations still required.']].map(([n,t,d])=><div className="future" key={n}><span>{n}</span><b>{t}</b><p>{d}</p><Status>Evidence pending</Status></div>)}</div></Card>
 <Card title="Research integrity and provenance"><p className="muted">Every chart in this dashboard is read from a saved project file. New placement runs call the existing Python implementations using bounded parameters and are explicitly labelled as simulations. The interface does not modify E01–E25 experiment artefacts.</p><p className="muted">External sources: Internet Topology Zoo and the Canadian Institute for Cybersecurity's CIC-IDS2017 dataset.</p></Card></div>
}
function App(){
 const [view,setView]=useState('overview'),[menu,setMenu]=useState(false);
 const {data:topologies,error}=useFetch('/topologies');const {data:health}=useFetch('/health');
 const screen={overview:<Overview/>,topology:<TopologyExplorer topologies={topologies||[]}/>,placement:<PlacementLab topologies={topologies||[]}/>,experiments:<Experiments/>,robustness:<Robustness/>,ids:<IDS/>,about:<About/>}[view];
 return <div className="app"><aside className={'sidebar '+(menu?'open':'')}><div className="brand"><div className="brandmark"><Network size={22}/></div><div><strong>SENSOR<span>PLACEMENT</span></strong><small>COMP1805 · RESEARCH PLATFORM</small></div></div><div className="navlabel">WORKSPACE</div><nav>{VIEWS.map(({id,label,icon:Icon})=><button className={'navitem '+(view===id?'active':'')} key={id} onClick={()=>{setView(id);setMenu(false);window.scrollTo(0,0)}}><Icon size={18}/>{label}{view===id&&<span className="navactive"/>}</button>)}</nav><div className="sidebottom"><div className="sidenote"><Shield size={19}/><div><b>Simulation environment</b><p>Not an operational IDS or a live-network monitor.</p></div></div><a className="sidelink" href="https://github.com/FrancescoGuerriero/COMP1805_SensorPlacement_CODE_AND_EVIDENCE" target="_blank" rel="noopener noreferrer"><GitBranch size={16}/> Project source <ArrowRight size={15}/></a></div></aside>
 <div className="shell"><header className="topbar"><button className="mobilemenu" aria-label="Toggle navigation" onClick={()=>setMenu(!menu)}><Layers size={21}/></button><div className="crumb">COMP1805 <span>/</span> {VIEWS.find(v=>v.id===view)?.label}</div><div className="topactions"><Status tone={health?.status==='ok'?'good':'bad'}>{health?.status==='ok'?'API connected':'API disconnected'}</Status><span className="headeravatar">NC</span></div></header><main>{screen}</main><footer><span>COMP1805 Natural Computing · E01–E25</span><span>Research dashboard · Data provenance and limitations preserved</span></footer></div>{menu&&<button className="scrim" aria-label="Close navigation" onClick={()=>setMenu(false)}/>}
 </div>
}
createRoot(document.getElementById('root')).render(<App/>);
