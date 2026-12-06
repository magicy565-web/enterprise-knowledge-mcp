import { createHash } from 'node:crypto';
import { spawn } from 'node:child_process';
import { mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';
import { independentReview } from './buyer-reviewer.mjs';

const self = fileURLToPath(new URL('./buyer-audit-main.mjs',import.meta.url));
const reviewer = 'OpenMaus independent geo-audit';
const marker = '[OpenMaus GEO repair ';
const digest = value => createHash('sha256').update(value).digest('hex');

function recordPath(root,id,rev) {
  return join(root,'buyer-audit-runs',digest(id),String(rev)+'.json');
}
export function auditProgress(root,id,rev) {
  try { return JSON.parse(readFileSync(recordPath(root,id,rev),'utf8')); }
  catch (e) { if (e.code !== 'ENOENT') throw e; }
}
function record(root,id,rev,data) {
  const path=recordPath(root,id,rev);
  mkdirSync(join(root,'buyer-audit-runs',digest(id)),{recursive:true});
  const tmp=path+'.'+process.pid+'.tmp';
  writeFileSync(tmp,JSON.stringify(data,null,2));
  renameSync(tmp,path);
}

export function wakeBuyerAudit(root,state,{retry=false}={}) {
  if (!state.buyerAudit || state.preview?.previewRevision !== state.contentRevision) return;
  const rev=state.contentRevision;
  const previous=auditProgress(root,state.id,rev);
  const failedBuild=previous?.buildId && state.sites.builds.some(j=>j.buildId===previous.buildId && j.status==='failed');
  if (retry && (previous?.status==='error' || failedBuild)) record(root,state.id,rev,{...previous,status:'pending'});
  else if (previous && ['approved','returned','manual','error','superseded'].includes(previous.status)) return;
  const child=spawn(process.execPath,[self,root,state.id,String(rev)],{detached:true,windowsHide:true,stdio:'ignore'});
  child.once('error',e=>record(root,state.id,rev,{status:'error',error:e.message}));
  child.unref();
}

function currentReview(state,rev) {
  return state.reviewHistory.findLast(r=>(r.target??'local')==='local' && r.previewRevision===rev);
}

function readCandidate(rt,id,gate) {
  let size=0;
  const pages=Object.create(null);
  for (const page of gate.pages) {
    let offset=0, html='';
    do {
      const {excerpt}=rt.getPrepublishAudit({projectId:id,candidatePage:page,sourceHash:gate.sourceHash,offset});
      if (!excerpt) throw new Error('Candidate changed during read.');
      size+=excerpt.html.length;
      if (size>180000) throw new Error('Candidate exceeds the automatic review context. Use independent manual review.');
      html+=excerpt.html;
      offset=excerpt.nextOffset;
    } while (offset!==null);
    pages[page]=html;
  }
  return pages;
}

const priorityOrder = ['high','medium','low'];
function validateDiscovery(report,input) {
  const questions = new Map();
  const distinct = new Set();
  for (const {id,question} of report.answers) {
    const key=question?.trim().toLowerCase();
    if (!id?.trim() || !key || questions.has(id) || distinct.has(key)) {
      throw new Error('Discovered questions must have distinct IDs and text.');
    }
    questions.set(id,question);
    distinct.add(key);
  }
  if (!questions.size) throw new Error('No observable buyer decision was reviewed.');
  for (const {id,question} of input.baselineQuestions ?? []) {
    if (questions.get(id)!==question) throw new Error('A previously discovered buyer question was dropped or changed.');
  }
  for (const resolution of report.verifiedResolutions) {
    if (!resolution.evidenceQuote?.trim() || !input.evidence.includes(resolution.evidenceQuote)) {
      throw new Error('Independent resolution must cite the company material as well as the revision.');
    }
  }
  for (const f of report.findings) {
    if (!questions.has(f.questionId) || !priorityOrder.includes(f.priority) ||
        !f.buyerImpact?.trim() || !f.location?.trim()) throw new Error('Finding lacks a buyer impact, location or priority.');
    if (!Object.hasOwn(input.pages,f.page) || !f.pageQuote?.trim() || !input.pages[f.page].includes(f.pageQuote)) {
      throw new Error('Cannot locate the passage targeted for repair.');
    }
    if ((f.owner==='builder' || f.evidenceQuote) &&
        (!f.evidenceQuote?.trim() || !input.evidence.includes(f.evidenceQuote))) {
      throw new Error('Repair is missing a traceable company source.');
    }
  }
}

export function checkReport(report,input) {
  if (input.questions) {
    const ids=new Set(input.questions.map(q=>q.id));
    for (const entry of report.answers) {
      if (!ids.delete(entry.id)) throw new Error('Unexpected or duplicate buyer answer.');
    }
    if (ids.size) throw new Error('Review omitted a buyer question.');
  } else {
    validateDiscovery(report,input);
  }
  const seoPages=new Set(Object.keys(input.pages));
  for (const entry of report.seo) seoPages.delete(entry.page);
  if (seoPages.size) throw new Error('Review omitted a page.');
  for (const e of [...report.answers,...report.seo,...report.verifiedResolutions]) {
    if (!Object.hasOwn(input.pages,e.page) || !e.quote?.trim() || !input.pages[e.page].includes(e.quote)) {
      throw new Error('Review evidence does not match the candidate.');
    }
  }
  for (const f of report.findings) {
    if (!Object.hasOwn(input.pages,f.page) || ![f.issue,f.action,f.acceptance].every(v=>v?.trim())) throw new Error('Incomplete repair instruction.');
  }
  if ((report.decision==='approved') !== (report.findings.length===0)) throw new Error('Review decision and findings disagree.');
  if (report.decision==='approved' && report.answers.some(a=>a.status==='conflict')) throw new Error('Conflicting evidence still needs review.');
  const known=new Set(input.openFindings.map(f=>f.id));
  for (const r of report.verifiedResolutions) {
    if (!known.delete(r.id) || !r.note?.trim()) throw new Error('Unknown, repeated or unexplained resolution.');
  }
  if (report.decision==='approved' && known.size) throw new Error('Previous findings lack independent verification.');
}

// The OS lock serializes duplicate completions across processes. The existing Builder
// owns the repair job, its persisted source snapshot, and the next preview revision.
export async function runBuyerAudit(root,rt,id,rev,{review=independentReview,wakeBuild}={}) {
  const project=()=>rt.getProject({projectId:id});
  let state=project();
  if (!state.buyerAudit || state.contentRevision!==rev || state.preview?.previewRevision!==rev) return;
  const previous=auditProgress(root,id,rev);
  if (previous && ['approved','returned','manual','error','superseded'].includes(previous.status)) return;
  const save=(status,extras={})=>record(root,id,rev,{...auditProgress(root,id,rev),status,revision:rev,...extras});
  try {
    const gate=rt.getPrepublishAudit({projectId:id});
    if (!gate.sourceHash) throw new Error(gate.reason || 'Candidate unavailable.');
    const repair=state.sites.builds.findLast(j=>j.delivery==='preview' && j.previewRevision===rev && j.brief?.request?.startsWith(marker));
    const discovery=!state.buyerAudit.questions;
    let signed=currentReview(state,rev);
    if (signed && signed.discoveryAudit?.reviewer!==reviewer) return save('manual');
    let report=previous?.report;
    if (!signed) {
      const openFindings=state.openFindings.filter(f=>(f.target??'local')==='local');
      const owned=new Set(state.reviewHistory.filter(r=>r.discoveryAudit?.reviewer===reviewer)
        .flatMap(r=>r.findings.filter(f=>f.origin!=='reference').map(f=>f.id)));
      if (openFindings.some(f=>!owned.has(f.id))) return save('manual',{reason:'An existing finding needs its own reviewer.'});
      const pages=readCandidate(rt,id,gate);
      const input={...state.buyerAudit,revision:rev,sourceHash:gate.sourceHash,pages,openFindings:openFindings.map(({id,issue})=>({id,issue})),
        automatedFindings:gate.automatedFindings};
      if (discovery && repair) {
        const parent=auditProgress(root,id,repair.contentRevision);
        if (!parent?.report?.answers?.length || parent.buildId!==repair.buildId) {
          throw new Error('Missing original discovery review for the Builder repair.');
        }
        input.baselineQuestions=parent.report.answers.map(({id,question})=>({id,question}));
      }
      save('reviewing',{sourceHash:gate.sourceHash});
      report=await review(input);
      checkReport(report,input);
      if (discovery) report.findings.sort((a,b)=>priorityOrder.indexOf(a.priority)-priorityOrder.indexOf(b.priority));
      // The state may have changed while the independent model was reading.
      const fresh=project();
      if (fresh.contentRevision!==rev) return save('superseded');
      if (currentReview(fresh,rev) || JSON.stringify(fresh.openFindings)!==JSON.stringify(state.openFindings)) {
        return save('manual',{reason:'The review or its open findings changed during the audit.'});
      }
      save('reviewing',{report});
      const observation=({page,quote,basis,observation,id,status,question})=>({page,quote,basis,
        observation:[id,status,question,observation].filter(Boolean).join(' ')});
      state=rt.submitReview({projectId:id,expectedRevision:fresh.revision,previewRevision:rev,
        decision:report.decision,summary:report.summary,
        findings:report.findings.map(f=>({stage:'discovery',issue:[f.priority,f.questionId,f.page,f.location,f.issue,f.action,f.acceptance].filter(Boolean).join(' | ')})),
        resolutions:report.verifiedResolutions.map(r=>({id:r.id,note:r.note+' | '+r.quote})),
        discoveryAudit:{sourceHash:gate.sourceHash,reviewer,geo:report.answers.map(observation),seo:report.seo}});
      signed=currentReview(state,rev);
    }
    if (signed.decision==='approved') return save('approved');
    const actionable=report?.findings.filter(f=>f.owner==='builder') ?? [];
    if (!report || repair || report.decision!=='changes_requested' || !actionable.length ||
        (!discovery && actionable.length!==report.findings.length) ||
        signed.findings.some(f=>f.origin==='reference')) return save('manual');
    const request=marker+rev+' '+gate.sourceHash+']\n'+
      'Repair only the cited passages in the existing preview. Preserve other files and content. '+
      'Use the following approved product evidence, correction and acceptance checks. Return the local preview only.\n'+
      JSON.stringify({evidence:state.buyerAudit.evidence,findings:actionable});
    const job=rt.beginSitesBuild({projectId:id,expectedRevision:state.revision,delivery:'preview',
      brief:request,focusFiles:[...new Set(actionable.map(f=>f.page))],addressedStages:['discovery']});
    if (!wakeBuild) ({wakeSitesWorker:wakeBuild}=await import('./sites-worker.mjs'));
    save('repair_queued',{buildId:job.buildId});
    // The original Sites worker may still hold its project lock when the review completes.
    for (let n=0;n<20;n++) {
      const active=rt.getSitesBuild({projectId:id,buildId:job.buildId});
      if (active.status==='failed') throw new Error(active.error || 'Builder repair failed.');
      if (active.status!=='queued') return save('returned',{buildId:job.buildId});
      await wakeBuild(root,active);
      await delay(250);
    }
    throw new Error('Builder did not claim its queued preview repair.');
  } catch (e) {
    save('error',{error:String(e.message).slice(0,900)});
  }
}
