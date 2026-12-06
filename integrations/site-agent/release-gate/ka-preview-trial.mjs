// Run the real, preview-only loop against the fixed travel-rod panel from geo-agent-mcp.
import assert from 'node:assert/strict';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {setTimeout as sleep} from 'node:timers/promises';
import {pathToFileURL} from 'node:url';

const [fixtures, outputParent] = process.argv.slice(2);
if (!fixtures || !outputParent || !process.env.OPENMAUS_SITE_AGENT) {
  throw new Error('Set OPENMAUS_SITE_AGENT and supply the KA fixture directory and an existing output directory.');
}
const {createRuntime}=await import(pathToFileURL(join(resolve(process.env.OPENMAUS_SITE_AGENT),'runtime.mjs')));
const root=await mkdtemp(join(resolve(outputParent),'ka-preview-'));
const rt=createRuntime(root);
try {
  const html=await readFile(join(fixtures,'candidate.html'),'utf8');
  const before=html.replace('<p>Rod packed length: 63 cm.</p>','');
  assert.notEqual(html,before,'Expected the catalogued LEGEND packed length.');
  const projectId=rt.createProject({name:'KA travel rod comparison'}).id;
  const state=()=>rt.getProject({projectId});
  const live=()=>({projectId,expectedRevision:state().revision});
  const panel=JSON.parse(await readFile(join(fixtures,'panel.json'),'utf8'));
  rt.configureBuyerAudit({...live(),questions:panel.map(({id,question})=>({id,question})),
    evidence:await readFile(join(fixtures,'sources.md'),'utf8'),
    releaseBrief:'Each listed rod must show its catalogue rod-only packed length in its own model section. Qualify availability, case fit and airline conditions. Unknown stock, airline permission and undocumented uses can remain conditional. Preserve the other visible content and markup.'});
  const job=rt.beginSitesBuild({...live(),delivery:'preview',brief:'Local comparison page of KA travel rods'});
  rt.recordSitesBuild({projectId,buildId:job.buildId,attempt:job.attempt,status:'building'});
  // Supply only the initial candidate. The production Builder owns the full repair.
  rt.finishSitesPreview(job,{'index.html':before});
  await writeFile(join(root,'before.html'),before);
  console.log('Local preview trial: '+root);
  const deadline=Date.now()+30*60*1000;
  for (;;) {
    const current=state(), gate=rt.getPrepublishAudit({projectId});
    assert.ok(current.sites.builds.every(b=>b.delivery==='preview'));
    const failed=current.sites.builds.find(b=>b.status==='failed');
    if (failed || ['error','manual','superseded'].includes(gate.buyerAudit?.status)) {
      throw new Error(failed?.error || gate.buyerAudit.error || gate.buyerAudit.reason || gate.buyerAudit.status);
    }
    if (gate.buyerAudit?.status==='approved') {
      const [first,second]=current.reviewHistory;
      assert.equal(first.decision,'changes_requested');
      assert.equal(second.decision,'approved');
      assert.ok(second.resolutions.some(r=>first.findings.some(f=>f.id===r.id)));
      const after=rt.getPrepublishAudit({projectId,candidatePage:'index.html',sourceHash:gate.sourceHash}).excerpt.html;
      const legend=after.match(/<section id="legend">([\s\S]*?)<\/section>/i)?.[1] ?? '';
      assert.match(legend,/63\s*cm/i);
      assert.match(legend,/224\s*cm/i);
      assert.notEqual(first.discoveryAudit.sourceHash,second.discoveryAudit.sourceHash);
      await writeFile(join(root,'after.html'),after);
      await writeFile(join(root,'review.json'),JSON.stringify({projectId,history:current.reviewHistory,gate},null,2));
      console.log(second.summary);
      break;
    }
    if (Date.now()>deadline) throw new Error('Local review timed out. Inspect the retained preview project.');
    await sleep(2000);
  }
} finally { rt.close(); }
