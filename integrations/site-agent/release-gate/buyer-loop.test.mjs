import assert from 'node:assert/strict';
import {mkdtemp, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join, resolve} from 'node:path';
import {pathToFileURL} from 'node:url';
import test from 'node:test';

const site=resolve(process.env.OPENMAUS_SITE_AGENT);
const load=name=>import(pathToFileURL(join(site,name)));
const {createRuntime}=await load('runtime.mjs');
const {runBuyerAudit,checkReport}=await load('buyer-audit-worker.mjs');
const wrong='<p>Rod packed length: 63 mm.</p>';
const right='<p>Rod packed length: 63 cm.</p>';
const title='<title>Travel rods</title>';
const first=title+'<h2>LEGEND</h2>';
const questions=[{id:'length',question:'What is the rod packed length?'}];
const input={releaseBrief:'Show the packed rod length.',evidence:'LEGEND spinning: 63 cm packed.',questions};

async function setup(t) {
  const root=await mkdtemp(join(tmpdir(),'maus-buyer-loop-'));
  const queued=[];
  const rt=createRuntime(root,{scheduleBuyerAudit:(_,s)=>{if(s.buyerAudit && s.preview) queued.push(s.contentRevision);}});
  t.after(async()=>{rt.close();await rm(root,{recursive:true,force:true});});
  const id=rt.createProject({name:'Preview test'}).id;
  const state=()=>rt.getProject({projectId:id});
  const live=()=>({projectId:id,expectedRevision:state().revision});
  function finish(job,html) {
    rt.recordSitesBuild({projectId:id,buildId:job.buildId,attempt:job.attempt,status:'building'});
    rt.finishSitesPreview(job,{'index.html':html});
  }
  rt.configureBuyerAudit({...live(),...input});
  finish(rt.beginSitesBuild({...live(),delivery:'preview',brief:'Buyer comparison'}),first);
  return {rt,id,root,state,live,queued,finish};
}

function assessment({pages,openFindings}) {
  const valid=pages['index.html'].includes(right);
  const text={page:'index.html',basis:'Supplied model specification',observation:'Verified the model row.'};
  const quote=valid?right:'<h2>LEGEND</h2>';
  return {decision:valid?'approved':'changes_requested',summary:valid?'Correct unit and value.':'Add the missing packed length.',
    answers:[{...text,id:'length',status:valid?'complete':'partial',quote}],
    seo:[{...text,quote:title,indexing:'index'}],
    findings:valid?[]:[{page:'index.html',owner:'builder',issue:'Missing or wrong length.',action:'Add 63 cm under LEGEND.',acceptance:'Verify length in its model row.'}],
    verifiedResolutions:valid?openFindings.map(f=>({id:f.id,page:'index.html',quote,note:'63 cm matches the model.'})):[]};
}

test('preview rejection creates a single Builder job; a fresh review closes the original finding',async t=>{
  const f=await setup(t);
  const calls=[];
  const review=async data=>{calls.push(data);return assessment(data);};
  const wakeBuild=async (_,job)=>{
    assert.equal(job.delivery,'preview');
    assert.match(job.brief.request,/Add 63 cm under LEGEND/);
    f.finish(job,first+right);
  };
  await runBuyerAudit(f.root,f.rt,f.id,1,{review,wakeBuild});
  assert.deepEqual(f.queued,[1,2]);
  await runBuyerAudit(f.root,f.rt,f.id,1,{review,wakeBuild});
  await runBuyerAudit(f.root,f.rt,f.id,2,{review,wakeBuild});
  await runBuyerAudit(f.root,f.rt,f.id,2,{review,wakeBuild});
  assert.equal(calls.length,2);
  assert.equal(calls[1].openFindings.length,1);
  assert.equal(f.state().openFindings.length,0);
  assert.deepEqual(f.state().reviewHistory.map(r=>r.decision),['changes_requested','approved']);
  assert.deepEqual(f.state().sites.builds.map(j=>j.delivery),['preview','preview']);
});

test('a failed correction returns to the owner without another automatic edit', async t=>{
  const f=await setup(t);
  const run=rev=>runBuyerAudit(f.root,f.rt,f.id,rev,{review:assessment,wakeBuild:async (_,j)=>f.finish(j,first+wrong)});
  await run(1); await run(2);
  const gate=f.rt.getPrepublishAudit({projectId:f.id});
  assert.equal(gate.status,'changes_requested');
  assert.equal(gate.buyerAudit.status,'manual');
  assert.equal(f.state().sites.builds.length,2);
});

test('an unresolved product fact is returned without guessing or dispatching Builder', async t=>{
  const f=await setup(t);
  await runBuyerAudit(f.root,f.rt,f.id,1,{review:data=>{
    const r=assessment(data);r.findings[0].owner='product_owner';return r;
  },wakeBuild:()=>assert.fail('unexpected edit')});
  assert.equal(f.state().sites.builds.length,1);
  assert.equal(f.rt.getPrepublishAudit({projectId:f.id}).buyerAudit.status,'manual');
});

test('a superseded candidate cannot receive a stale approval',async t=>{
  const f=await setup(t);
  await runBuyerAudit(f.root,f.rt,f.id,1,{review:data=>{
    f.finish(f.rt.beginSitesBuild({...f.live(),delivery:'preview',brief:'User revision'}),first+right);
    return assessment(data);
  }});
  assert.equal(f.state().reviewHistory.length,0);
  assert.equal(f.state().contentRevision,2);
});

test('a review must cover the panel, every page and any resolution with actual quotes',()=>{
  const data={pages:{'index.html':first+right},questions,openFindings:[{id:'original',issue:'Length missing'}]};
  for (const invalidate of [
    r=>{r.answers=[];},r=>{r.seo=[];},r=>{r.answers[0].quote=wrong;},
    r=>{r.verifiedResolutions=[];},r=>{r.verifiedResolutions[0].id='other';},
    r=>{r.answers[0].status='conflict';},
  ]) {
    const r=assessment(data);invalidate(r);assert.throws(()=>checkReport(r,data));
  }
});
