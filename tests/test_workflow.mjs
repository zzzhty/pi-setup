import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { runWorkflow, loadAgentRegistry, createWorkflowStorage } from '@quintinshaw/pi-dynamic-workflows';

const expectedScript = readFileSync(new URL('../workflows/review-delivery.js', import.meta.url), 'utf8');
const savedWorkflow = createWorkflowStorage(process.cwd()).load('review-delivery');
assert.equal(savedWorkflow?.source, 'user');
assert.equal(savedWorkflow.script, expectedScript);
assert.equal(savedWorkflow.parameters.head.required, true);
assert.equal(savedWorkflow.parameters.criteria.required, true);
const script = savedWorkflow.script;
const role = loadAgentRegistry(process.cwd(), {userDir: fileURLToPath(new URL('../agents/', import.meta.url)), projectDir: 'missing-fixture-project', legacyUserDir: 'missing-fixture-legacy'}).get('delivery-readonly');
assert.deepEqual(role.tools, ['read', 'grep', 'find', 'ls']);
assert.equal(savedWorkflow.parameters.inspectModel.required, true);
assert.equal(savedWorkflow.parameters.reviewModel.required, true);
const head = 'a'.repeat(40);
const modelArgs = {inspectModel: 'fixture/first-model:medium', reviewModel: 'other/second-model:high'};
const evidence = {head, verdict: 'PASS', evidence: 'synthetic evidence'};
const journal = new Map();
let calls = [];
let responses = [evidence, evidence];
const options = {
  cwd: process.cwd(), args: {head, criteria: 'synthetic acceptance', ...modelArgs},
  agentRegistry: new Map([[role.name, role]]),
  concurrency: 2, maxAgents: 4, agentRetries: 0, persistLogs: false,
  runId: 'fixture',
  agent: { async run(prompt, opt) {
    calls.push({label:opt.label, model:opt.model, tools:opt.toolNames});
    assert.deepEqual(opt.toolNames, role.tools);
    return responses.shift();
  }},
  onAgentJournal(entry) { journal.set(`${entry.runId}:${entry.index}`, entry); },
};
let result = await runWorkflow(script, options);
assert.equal(result.result.verdict, 'PASS');
assert.deepEqual(calls.map(c=>c.model), [modelArgs.inspectModel, modelArgs.reviewModel]);
// A missing worker model must stop before dispatch.
calls = [];
await assert.rejects(runWorkflow(script, {...options, args: {head, criteria: 'synthetic acceptance'}}), /Supply inspectModel/);
assert.equal(calls.length, 0);
const saved = new Map(journal);
assert.equal(saved.size, 2);
calls = []; responses = [];
result = await runWorkflow(script, {...options, resumeJournal: saved, resumeFromRunId:'fixture'});
assert.equal(result.result.verdict, 'PASS'); assert.equal(calls.length, 0);
calls = []; responses = [evidence];
result = await runWorkflow(script, {...options, resumeJournal: new Map([...saved].slice(0,1)), resumeFromRunId:'fixture'});
assert.equal(result.result.verdict, 'PASS'); assert.deepEqual(calls.map(c=>c.label), ['review']);
calls = []; responses = [evidence, null];
result = await runWorkflow(script, {...options, onAgentJournal:undefined});
assert.equal(result.result.verdict, 'UNKNOWN');
calls = []; responses = [{...evidence, head:'b'.repeat(40)}];
result = await runWorkflow(script, {...options, onAgentJournal:undefined});
assert.equal(result.result.verdict, 'UNKNOWN'); assert.equal(calls.length, 1);
assert.equal(result.result.inspected.head, 'b'.repeat(40));
assert.match(result.result.reason, /missing, mismatched, or inconclusive/);
calls = []; responses = [{...evidence, verdict:'FAIL'}];
result = await runWorkflow(script, {...options, onAgentJournal:undefined});
assert.equal(result.result.verdict, 'FAIL'); assert.equal(calls.length, 1);
assert.deepEqual(result.result.inspected, {...evidence, verdict:'FAIL'});
assert.equal(result.result.reason, 'Inspection reported failure');
calls = []; responses = [null];
result = await runWorkflow(script, {...options, onAgentJournal:undefined});
assert.equal(result.result.verdict, 'UNKNOWN'); assert.equal(calls.length, 1);
assert.equal(result.result.inspected, null);
calls = []; responses = [{...evidence, head:'b'.repeat(40), verdict:'FAIL'}];
result = await runWorkflow(script, {...options, onAgentJournal:undefined});
assert.equal(result.result.verdict, 'UNKNOWN'); assert.equal(calls.length, 1);
// Exercise the actual runtime concurrency and deterministic bounded retry with
// a mocked worker, not a provider call.
let active = 0, peak = 0, launches = 0;
const parallelScript = `export const meta={name:'parallel_fixture',description:'concurrency fixture'}; return await parallel([1,2,3].map(n=>()=>agent(String(n))));`;
result = await runWorkflow(parallelScript, {...options, runId:'parallel', onAgentJournal:undefined, agent:{async run(prompt){launches++; active++; peak=Math.max(peak,active); await new Promise(r=>setTimeout(r,20)); active--; return prompt;}}});
assert.equal(launches,3); assert.equal(peak,2); assert.deepEqual(result.result,['1','2','3']);
let attempts=0;
result=await runWorkflow(`export const meta={name:'retry_fixture',description:'retry fixture'}; return await gate(()=>agent('attempt'), x=>({ok:x==='pass'}), {attempts:2});`, {...options,runId:'retry',onAgentJournal:undefined,agent:{async run(){return ++attempts===1?'fail':'pass';}}});
assert.equal(attempts,2); assert.equal(result.result.ok,true);
console.log('Workflow SDK: model routing, read-only role, replay, invalid evidence, parallel and gate checks passed (mocked workers).');
