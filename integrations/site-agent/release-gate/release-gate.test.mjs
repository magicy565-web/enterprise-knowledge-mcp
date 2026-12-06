import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, resolve } from 'node:path';
import test from 'node:test';
import { pathToFileURL } from 'node:url';

const install = resolve(process.env.OPENMAUS_SITE_AGENT);
const { createRuntime } = await import(pathToFileURL(join(install, 'runtime.mjs')));

function setup(t) {
  const root = mkdtempSync(join(tmpdir(), 'openmaus-release-test-'));
  const runtime = createRuntime(root);
  t.after(() => {
    runtime.close();
    assert.equal(dirname(root), resolve(tmpdir()));
    rmSync(root, {recursive:true, force:true});
  });
  const projectId = runtime.createProject({name:'模拟鞋厂'}).id;
  const state = () => runtime.getProject({projectId});
  const live = () => ({projectId,expectedRevision:state().revision});
  function finish(terms = '红色款 120 双起订', head = '') {
    const job = runtime.beginSitesBuild({...live(),delivery:'preview',brief:'采购页 '+terms+head});
    runtime.recordSitesBuild({projectId,buildId:job.buildId,attempt:1,status:'building'});
    runtime.finishSitesPreview(job, {'index.html':'<title>SIM-77</title>'+head+'<h1>SIM-77</h1><p>'+terms+'</p>'});
    return runtime.getPrepublishAudit({projectId});
  }
  function review(gate, overrides = {}) {
    const evidence = {page:'index.html',quote:'红色款 120 双起订',basis:'模拟企业审核 r2，SIM-77，红色',observation:'数量、单位和适用款色一致'};
    const discoveryAudit = {reviewer:'独立验收',sourceHash:gate.sourceHash,geo:[evidence],
      seo:[{...evidence,quote:'<title>SIM-77</title>',basis:'可收录采购页',observation:'标题标识款号',indexing:'index'}]};
    return runtime.submitReview({...live(),previewRevision:gate.previewRevision,decision:'approved',
      summary:'核对候选文件',findings:[],discoveryAudit,...overrides});
  }
  function mcp(name,args) {
    const req = {jsonrpc:'2.0',id:1,method:'tools/call',params:{name,arguments:args}};
    const run = spawnSync(process.execPath,[join(install,'server.mjs')],{
      input:JSON.stringify(req)+'\n', encoding:'utf8',windowsHide:true,
      env:{...process.env,MAUS_SITE_PROJECTS:root}
    });
    assert.equal(run.status,0,run.stderr);
    return JSON.parse(run.stdout.trim()).result;
  }
  return {runtime,projectId,state,live,finish,review,mcp};
}

test('Builder opens one review, serves the candidate through MCP, and rejects an unreviewed release', t => {
  const f = setup(t), gate = f.finish();
  assert.equal(gate.status,'pending');
  f.runtime.buildPreview(f.live());
  assert.equal(f.state().tasks.filter(task => task.id === 'geo-seo-'+gate.previewRevision).length,1);
  const read = f.mcp('getReviewCoverage',{projectId:f.projectId,sourceHash:gate.sourceHash,candidatePage:'index.html'});
  assert.match(read.structuredContent.prepublishAudit.excerpt.html,/红色款 120 双起订/);
  const denied = f.mcp('beginSitesBuild',f.live());
  assert.equal(denied.isError,true);
  assert.match(denied.content[0].text,/复核尚未通过/);
  assert.equal(f.state().sites.builds.filter(job => job.delivery === 'deploy').length,0);
});

test('an exact signed revision can queue once and a new candidate needs new evidence', t => {
  const f = setup(t), gate = f.finish();
  assert.throws(() => f.review({...gate,sourceHash:'a'.repeat(64)}),/摘要/);
  f.review(gate);
  const request = f.live();
  const job = f.runtime.beginReviewedDeployment(request);
  assert.equal(f.runtime.beginReviewedDeployment(request).buildId,job.buildId);
  assert.equal(f.runtime.checkDeploymentReview({projectId:f.projectId,buildId:job.buildId}),gate.sourceHash);
  const newer = f.finish('红色款 200 双起订');
  assert.notEqual(newer.sourceHash,gate.sourceHash);
  assert.throws(() => f.review(newer),/证据/);
  assert.throws(() => f.runtime.beginReviewedDeployment(f.live()),/复核尚未通过/);
  assert.throws(() => f.runtime.checkDeploymentReview({projectId:f.projectId,buildId:job.buildId}));
  assert.equal(f.runtime.getPrepublishAudit({projectId:f.projectId,sourceHash:gate.sourceHash,candidatePage:'index.html'}).status,'blocked');
});

test('an independent rejection returns the issue to its owner; audit is required beyond a generic review', t => {
  const f = setup(t), gate = f.finish();
  f.runtime.submitReview({...f.live(),previewRevision:gate.previewRevision,decision:'approved',summary:'版式通过',findings:[]});
  assert.throws(() => f.runtime.beginReviewedDeployment(f.live()),/复核尚未通过/);
  const state = f.review(gate,{decision:'changes_requested',summary:'需修改摘要',findings:[{stage:'discovery',issue:'补足搜索摘要，再核同一页。'}]});
  assert.equal(state.openFindings.at(-1).stage,'discovery');
  assert.equal(f.runtime.getPrepublishAudit({projectId:f.projectId}).status,'changes_requested');
  assert.throws(() => f.runtime.beginReviewedDeployment(f.live()),/复核尚未通过/);
});

test('SEO errors and noindex on an intended indexable page block approval', t => {
  const f = setup(t);
  assert.throws(() => f.review(f.finish('红色款 120 双起订','<meta content="NOINDEX, follow" name="ROBOTS">')),/noindex/);
  assert.throws(() => f.review(f.finish('红色款 120 双起订','<script type="application/ld+json">{</script>')),/SEO 错误/);
  const clean = f.finish('红色款 120 双起订','<!-- <meta name="robots" content="noindex"> -->');
  assert.equal(f.review(clean).status,'approved');
  assert.throws(() => f.runtime.beginReviewedDeployment({...f.live(),authoringMode:'sites'}),/预览/);
});
