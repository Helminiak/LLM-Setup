const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(__dirname + '/fleet_ui.html', 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1].replace(
  "document.addEventListener('click'",
  "globalThis.__test={segments,seriesFromHosts,summary,svg};document.addEventListener('click'"
);
const nodes = new Map();
const document = {getElementById(id){if(!nodes.has(id))nodes.set(id,{innerHTML:'',textContent:'',setAttribute(){}});return nodes.get(id)},addEventListener(){}};
const context = {document,fetch:()=>Promise.reject(Error('disabled in test')),setTimeout(){},AbortSignal:{timeout(){return null}},Date,Number,Math,Set,Map,Array,String,Object,isFinite};
vm.runInNewContext(script,context);
const {segments,seriesFromHosts,summary,svg} = context.__test;
const split = segments([[100,2],[101,null],[102,3],[110,4]],99,112);
assert.deepEqual(Array.from(split,x=>Array.from(x,p=>Array.from(p))),[[[100,2]],[[102,3]],[[110,4]]]);
assert.equal(segments([[0,2],[60,3],[180,4]],0,181,60).length,2,'missing one-minute bucket must break line');
assert.equal(segments([[0,2],[300,3],[900,4]],0,901,300).length,2,'missing five-minute bucket must break line');
const rendered = summary({summary:{current_tps:null,total_output_tokens:null,reporting_hosts:1,configured_hosts:3}});
assert.match(rendered,/Reporting hosts/);
assert.match(rendered,/1 \/ 3/);
assert.doesNotMatch(rendered,/null tok\/s/);
const covered = summary({summary:{loaded_models:4,generating_models:2,accelerator_util_pct:40,accelerator_util_coverage:.75}});
assert.match(covered,/Generating models/);
assert.match(covered,/Measured accelerator utilization/);
assert.match(covered,/40% · 3\/4/);
const partialModels = summary({summary:{active_workers:0,active_workers_partial:true,configured_workers:4,loaded_models:2,loaded_models_partial:true,generating_models:0,generating_models_partial:true}});
assert.match(partialModels,/≥ 0 \/ 4/);
assert.match(partialModels,/≥ 2/);
const series = seriesFromHosts([{key:'5090fe',label:'5090FE',hardware:'GPU',models:[{id:'same',model:'Model A',allocation:'GPU 0'}],trend:{models:{same:{points:[[100,2]]}}}}]);
assert.equal(series[0].key,'5090fe:GPU 0');
const graph=svg([{...series[0],points:[[100,2],[101,null],[102,3]]}],103,4);
assert.match(graph,/output tokens\/second/);
assert.match(graph,/Model A/);
assert.equal((graph.match(/<polyline/g)||[]).length,0,'null must break the line');
for (const window of [60,300,900,3600,21600,86400]) assert.match(html,new RegExp(`\\[${window},`));
console.log('fleet UI checks passed');
