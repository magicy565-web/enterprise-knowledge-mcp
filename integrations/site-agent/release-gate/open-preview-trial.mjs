// Exercise the installed Builder end-to-end. The initial candidate and company material
// are the only review inputs; a new project is retained for inspection after the run.
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {mkdtemp, readFile, writeFile} from 'node:fs/promises';
import {join, resolve} from 'node:path';
import {setTimeout as delay} from 'node:timers/promises';
import {pathToFileURL} from 'node:url';

const [pagePath, evidencePath, directory] = process.argv.slice(2);
if (!process.env.OPENMAUS_SITE_AGENT || !directory) {
  throw new Error('Set OPENMAUS_SITE_AGENT and supply a preview HTML file, company evidence file and existing output directory.');
}
const site = resolve(process.env.OPENMAUS_SITE_AGENT);
const {createRuntime} = await import(pathToFileURL(join(site,'runtime.mjs')));
const {auditProgress} = await import(pathToFileURL(join(site,'buyer-audit-worker.mjs')));
const root = await mkdtemp(join(resolve(directory),'discovery-'));
const page = await readFile(pagePath,'utf8');
const evidence = await readFile(evidencePath,'utf8');
const rt = createRuntime(root);
try {
  const projectId = rt.createProject({name:'Product preview'}).id;
  const state = () => rt.getProject({projectId});
  const live = () => ({projectId,expectedRevision:state().revision});
  rt.configureBuyerAudit({...live(),evidence});
  assert.deepEqual(state().buyerAudit,{evidence});
  const job = rt.beginSitesBuild({...live(),delivery:'preview',brief:'Product information page'});
  rt.recordSitesBuild({projectId,buildId:job.buildId,attempt:job.attempt,status:'building'});
  rt.finishSitesPreview(job,{'index.html':page});
  await writeFile(join(root,'before.html'),page);
  console.log('Project retained at '+root);
  const deadline = Date.now()+30*60*1000;
  let previous='';
  for (;;) {
    const st=state();
    const gate=rt.getPrepublishAudit({projectId});
    const status=gate.buyerAudit?.status;
    const current=st.contentRevision+' '+status;
    if (current!==previous) { console.log(current); previous=current; }
    assert.ok(st.sites.builds.every(b=>b.delivery==='preview'));
    const failed=st.sites.builds.find(b=>b.status==='failed');
    if (failed || status==='error') throw new Error(failed?.error ?? gate.buyerAudit.error);
    if (['approved','manual','superseded'].includes(status)) {
      let after='', offset=0;
      do {
        const {excerpt}=rt.getPrepublishAudit({projectId,candidatePage:'index.html',sourceHash:gate.sourceHash,offset});
        after+=excerpt.html;
        offset=excerpt.nextOffset;
      } while (offset!==null);
      const reviews=st.reviewHistory.map(h=>({
        revision:h.previewRevision,sourceHash:h.discoveryAudit.sourceHash,decision:h.decision,
        findingIds:h.findings.map(f=>f.id),resolutions:h.resolutions,
        report:auditProgress(root,projectId,h.previewRevision).report,
      }));
      const sha256=value=>createHash('sha256').update(value).digest('hex');
      await writeFile(join(root,'after.html'),after);
      await writeFile(join(root,'review.json'),JSON.stringify({inputs:{preview:sha256(page),evidence:sha256(evidence)},
        status,deliveries:st.sites.builds.map(b=>b.delivery),reviews},null,2)+'\n');
      console.log('Independent review receipts: '+join(root,'review.json'));
      break;
    }
    if (Date.now()>deadline) throw new Error('Timed out waiting for the local preview audit.');
    await delay(2000);
  }
} finally {rt.close();}
