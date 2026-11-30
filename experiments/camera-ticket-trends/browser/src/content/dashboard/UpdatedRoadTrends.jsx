import React,{useState} from "react";
import {EvidenceChart,DataComponent,DataTable,Dropdown,Button,useDataApp,chartConfigEntries} from "../../data-app-public.jsx";
import {saveCsv} from "./road-download.js";

const UNKNOWN="Unknown / ambiguous";
const names={lanes:"Travel lanes",width:"Paved road width",direction:"Traffic direction"};
const measures={corrected_index:"Corrected · own baseline = 1×",raw:"Weekly ticket count",index:"Raw tickets · own baseline = 1×",corrected:"Corrected · established cameras = 1×"};
const number=v=>v==null?"Unavailable":Number(v).toLocaleString("en-US",{maximumFractionDigits:2});
const download=(rows,name)=><Button onClick={()=>saveCsv(rows,name)}>Download CSV</Button>;

function TrendChart({id,title,rows,measure,smooth,colors,detail=false,queryId="road_updated_trends",children}){
  const ratio=measure!=="raw",y=detail?"mean":smooth==="4w"?"mean_4w":"mean";
  const fields=detail?["mean","median","ci_low","ci_high",...(ratio?["baseline_reference"]:[])]:[y];
  // A log axis cannot display zero; retain original values in sources and CSV.
  const display=rows.map(row=>({...row,...Object.fromEntries(fields.map(field=>[field,ratio&&row[field]<=0?null:row[field]]))}));
  // The shared renderer does not support benchmark annotations on logarithmic axes.
  // Draw the reviewed 1× reference field as a neutral series instead.
  if(ratio&&!detail) display.push(...[...new Map(rows.map(r=>[r.week,r])).values()].map(r=>({week:r.week,[y]:r.baseline_reference,series_label:"1× reference"})));
  const [chart]=chartConfigEntries({id:`${id}-${measure}`,title,rows:display,spec:{type:"line",x:"week",y:detail?fields:y,
    ...(detail?{}:{series:"series_label"}),yScale:ratio?"log":"linear",colors:{...colors,"1× reference":"#898781",baseline_reference:"#898781"},
    xLabel:"Weeks from revised activation (first full week = 1)",
    yLabel:ratio?"Relative level (×, log scale)":"Tickets / camera group / week",valueFormat:{style:"decimal",maximumFractionDigits:2}}});
  return <EvidenceChart {...chart} queryId={queryId} sourceRows={rows} height={325} variant="card"
    spec={{...chart.spec,stackable:false,valueDecimals:2,...(detail?{legend:{labels:{mean:"Weekly mean",median:"Weekly median",ci_low:"95% CI lower",ci_high:"95% CI upper",baseline_reference:"1× reference"}}}:{})}}>
    {children}
    <p className="ct-footnote">Source: issue #58 reviewed ticket outputs and supplied LION. {ratio?"Log scale; zero values remain in source/CSV but cannot be drawn. ":""}{detail?"Unsmoothed mean, median and pointwise 95% bootstrap bounds; unavailable for n < 2.":smooth==="4w"?"Trailing four-week means; first three weeks unavailable.":"Unsmoothed weekly means."}</p>
    <div className="road-chart-download">{download(rows,`${id}_${measure}.csv`)}</div>
  </EvidenceChart>;
}

export function UpdatedRoadTrends(){
  const {reviewedRows}=useDataApp();
  const [measure,setMeasure]=useState("corrected_index"),[smooth,setSmooth]=useState("4w");
  const [policy,setPolicy]=useState("intersection_only"),[baseline,setBaseline]=useState("0"),[showUnknown,setShowUnknown]=useState(false);
  const [dimension,setDimension]=useState("lanes"),[selectedGroup,setSelectedGroup]=useState("2 lanes"),[search,setSearch]=useState(""),[camera,setCamera]=useState(null);
  const accepts=r=>r.policy===policy&&r.baseline_min===Number(baseline)&&r.measure===measure;
  const trends=reviewedRows("road_updated_trends",[]).filter(accepts),coverage=reviewedRows("road_updated_coverage",[]).filter(accepts);
  const features=reviewedRows("road_updated_camera_features",[]),meta=reviewedRows("road_updated_metadata",[])[0]||{};
  const palette=meta.colors||[];
  const cohort=coverage.filter(r=>r.dimension==="lanes").reduce((n,r)=>n+r.cohort_n,0);
  const groups=coverage.filter(r=>r.dimension===dimension&&r.n>0).map(r=>r.group);
  const group=groups.includes(selectedGroup)?selectedGroup:groups[0];
  const detail=trends.filter(r=>r.dimension===dimension&&r.group===group);
  const category=r=>(policy==="intersection_only"?r.strict_match:r.any_match)?r[`${dimension}_group`]:UNKNOWN;
  const rawBaseline=new Map(reviewedRows("road_updated_series",[]).map(r=>[r.camera_id,r]));
  const directory=features.filter(r=>r.eligible_52w&&category(r)===group&&
    `${r.search_query} ${r.camera_id}`.toLowerCase().includes(search.trim().toLowerCase())&&
    (baseline==="0"||JSON.parse(rawBaseline.get(r.camera_id).weekly_payload).slice(0,13).reduce((s,w)=>s+w.raw,0)/13>=5));
  const selected=directory.find(r=>r.camera_id===camera)||directory[0];
  const payload=rawBaseline.get(selected?.camera_id);
  const history=payload?JSON.parse(payload.weekly_payload).map(r=>({...r,camera_id:selected.camera_id,
    week_start:new Date(Date.parse(payload.anchor+"T00:00:00Z")+(r.week-1)*7*86400000).toISOString().slice(0,10),
    mean:r[measure],mean_4w:null,baseline_reference:1,series_label:selected.camera_id})):[];
  return <article className="camera-trends shared-analysis road-trends">
    <DataComponent id="road-updated-controls" queryId="road_updated_coverage" title="Updated ticket trends by road characteristics" kind="table" variant="plain" sourceRows={coverage} displayRows={coverage}
      headerControls={<><Dropdown label="Measure" showLabel value={measure} onChange={setMeasure} choices={Object.keys(measures)} choiceLabels={measures}/><Dropdown label="Smoothing" showLabel value={smooth} onChange={setSmooth} choices={["4w","weekly"]} choiceLabels={{"4w":"Trailing four weeks",weekly:"Weekly mean"}}/></>}>
      <p>Speed cameras · 52 complete weeks · revised activation dates. Each camera group receives equal weight; the same histories enter every measure. The corrected own-baseline curve shows how a camera changed relative to its first 13 weeks after adjustment for permitted hours and shared calendar-week changes.</p>
      <div className="road-options"><Dropdown label="Road matching" showLabel value={policy} onChange={setPolicy} choices={["intersection_only","include_street_only"]} choiceLabels={{intersection_only:"Intersection street matches",include_street_only:"Also include street-only matches"}}/><Dropdown label="Baseline sensitivity" showLabel value={baseline} onChange={setBaseline} choices={["0","5"]} choiceLabels={{0:"All baselines",5:"At least 5 raw tickets/week"}}/><label><input type="checkbox" checked={showUnknown} onChange={e=>setShowUnknown(e.target.checked)}/> Show unknown / ambiguous curves</label></div>
      <div className="sa-stats" data-reviewed-rows><div><small>Revised speed-camera groups</small><strong>{number(meta.groups)}</strong></div><div><small>Complete histories after baseline filter</small><strong>{number(cohort)}</strong></div><div><small>Ticket issue-date cutoff</small><strong>{meta.cutoff}</strong></div></div>
      <p className="ct-footnote">This refresh updates processing, not the ticket extract date. High/medium activation confidence; left-censored and incomplete histories excluded. A+B samples are pooled for descriptive curves. Other dashboard tabs and the Historical version retain the earlier analysis.</p>
    </DataComponent>
    {Object.entries(names).map(([key,title])=>{
      const summary=coverage.filter(r=>r.dimension===key),unknown=summary.find(r=>r.group===UNKNOWN);
      const rows=trends.filter(r=>r.dimension===key&&r.n>0&&(showUnknown||r.group!==UNKNOWN)).map(r=>({...r,series_label:`${r.group} (n=${r.n})`}));
      const colors=Object.fromEntries(rows.map(r=>[r.series_label,palette[r.group===UNKNOWN?4:r.group_order]]));
      return <TrendChart key={key} id={`road-updated-${key}`} title={`${title} · ${measures[measure]}`} rows={rows} measure={measure} smooth={smooth} colors={colors}>
        <p className="ct-footnote">{number(cohort-(unknown?.cohort_n||0))} of {number(cohort)} histories have a resolved category; {number(unknown?.cohort_n)} remain unknown. {summary.some(r=>r.n>0&&r.n<10)?"Some categories have fewer than 10 cameras; inspect category sizes below. ":""}{key==="width"?"Both bounds of every candidate segment must fit the same width band.":key==="lanes"?"Travel lanes exclude parking; two-way roads include both directions.":"Direction describes the first named street, not the pair of crossing streets or a verified enforced approach."}</p>
      </TrendChart>;
    })}
    <div className="road-options"><Dropdown label="Road characteristic" showLabel value={dimension} onChange={setDimension} choices={Object.keys(names)} choiceLabels={names}/><Dropdown label="Road category" showLabel value={group||"Unavailable"} onChange={setSelectedGroup} choices={groups.length?groups:["Unavailable"]}/></div>
    <TrendChart id="road-updated-uncertainty" title={`${group||"No category"} · weekly variation and uncertainty`} rows={detail} measure={measure} smooth="weekly" detail colors={{mean:palette[0],median:palette[1],ci_low:palette[4],ci_high:palette[4]}}>
      <p className="ct-footnote">n={number(detail[0]?.n)}. Bounds use 500 whole-history resamples. They do not account for spatial dependence, estimated reference means, location uncertainty or historical road changes.</p>
    </TrendChart>
    <DataComponent id="road-updated-coverage" queryId="road_updated_coverage" title={`Category sizes and first-to-last comparison · ${measures[measure]}`} kind="table" variant="card" sourceRows={coverage} displayRows={coverage} headerControls={download(coverage,`road_updated_coverage_${measure}.csv`)}>
      <DataTable rows={coverage} rowKey={r=>`${r.dimension}-${r.group}`} searchable={false} label="Updated category coverage" columns={[{field:"dimension",label:"Characteristic",renderCell:v=>names[v]},{field:"group",label:"Category"},{field:"cohort_n",label:"Eligible n"},{field:"n",label:"Contributing n"},{field:"first_mean",label:"First 13 weeks",renderCell:number},{field:"last_mean",label:"Last 13 weeks",renderCell:number}]}/>
      <p className="ct-footnote">Each characteristic partitions the same cohort. Do not add across characteristics. Units follow the selected measure; normalized baselines exclude zero initial means. Unknown categories remain in this table even when their curves are hidden.</p>
    </DataComponent>
    <DataComponent id="road-updated-directory" queryId="road_updated_camera_features" title={`${group||"No category"} · cameras in this selection`} kind="table" variant="card" sourceRows={directory} displayRows={directory} headerControls={download(directory,"updated_road_members.csv")}>
      <DataTable rows={directory} rowKey="camera_id" searchable={false} label="Updated road category members" onRowSelect={r=>setCamera(r.camera_id)} rowActionLabel={r=>`Show updated history for ${r.search_query}`} toolbarControls={<input className="sa-search" aria-label="Search updated road members" placeholder="Search address or camera ID" value={search} onChange={e=>setSearch(e.target.value)}/>}
        columns={[{field:"search_query",label:"Address",presentation:"identity",secondaryField:"camera_id"},{field:"inferred_activation_date",label:"Revised activation"},{field:"activation_confidence",label:"Activation confidence"},{field:"match_status",label:"Road match"},{field:"lanes_group",label:"Lanes"},{field:"width_group",label:"Width"},{field:"direction_group",label:"Direction"}]}/>
      {!directory.length&&<p>No cameras match this category and search.</p>}
    </DataComponent>
    {history.length>0&&<TrendChart id="road-updated-camera" queryId="road_updated_series" title={`Updated history · ${selected.search_query}`} rows={history} measure={measure} smooth="weekly" colors={{[selected.camera_id]:palette[0]}}><p className="ct-footnote">{selected.camera_id}; revised activation {selected.inferred_activation_date}. Click a directory row to change the camera. The chart uses the updated data, independent of the historical Individual cameras tab.</p></TrendChart>}
    <details className="road-methods"><summary>Definitions, matching and interpretation</summary><p>Corrected = tickets ÷ permitted enforcement hours ÷ the same-week mean hourly rate of established cameras. References are at least 52 weeks old; at least 20 are required and the camera itself is excluded. Permitted hours are a schedule proxy, not measured uptime. The own-baseline measure divides this value by that camera’s initial 13-week mean before averaging.</p><p>Categories reuse the earlier first-named-street matching rules at high-confidence shared-locator coordinates: borough, exact normalized street names, within 60 m and connected nodes for intersections. Every plausible adjoining segment must agree; divided or ambiguous roadbeds remain Unknown. This is different from issue #58’s intersection-wide road-feature summaries.</p><p>Road conditions are not reconstructed at activation. These descriptive differences may reflect traffic, geography, rollout timing and sample selection. The correction reduces shared calendar changes; it does not establish a causal road or camera effect. The October 14, 2026 extract ends August 30, 2026.</p></details>
  </article>;
}
