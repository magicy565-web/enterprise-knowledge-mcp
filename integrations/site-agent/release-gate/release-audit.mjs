import { attributes } from './audit.mjs';

const taskTitle = '发布前 GEO/SEO 独立复核';
const taskDetail = '用 getReviewCoverage 取得 prepublishAudit。传 candidatePage、sourceHash 和 offset 分段读取成品 HTML。用 geo-audit 对照已授权事实，核对访客问答、适用范围和关键操作。按发布意图检查标题、抓取指令、结构化数据和链接。通过 reviewSiteVersion 回传 discoveryAudit，列明页面、原文、依据和复测结果。阻断项交回负责阶段。';

export function queueDiscoveryAudit(state) {
  if (!state.tasks.some(task => task.id === 'geo-seo-' + state.contentRevision)) {
    state.tasks.push({id: 'geo-seo-' + state.contentRevision, stage: 'review', kind: 'work',
      title: taskTitle, detail: taskDetail, status: 'open', createdRevision: state.revision + 1});
    return true;
  }
  return false;
}

export function discoveryStatus(state, candidate) {
  const preview = state.preview;
  if (!preview || preview.previewRevision !== state.contentRevision) return {status: 'needs_preview'};
  const last = state.reviewHistory.findLast(review =>
    (review.target ?? 'local') === 'local' && review.previewRevision === state.contentRevision);
  const approved = last?.decision === 'approved' && last.discoveryAudit?.sourceHash === candidate.sourceHash;
  return {status: last?.decision === 'changes_requested' ? 'changes_requested' : approved ? 'approved' : 'pending',
    projectId: state.id, previewRevision: preview.previewRevision, ...candidate,
    reviewTool: 'reviewSiteVersion', instructions: taskDetail};
}

export function validateDiscoveryAudit(files, candidate, report, decision) {
  if (report.sourceHash !== candidate.sourceHash) throw new Error('复核报告与本版候选页面摘要不一致。');
  if (decision === 'approved' && candidate.automatedFindings.some(item => item.severity === 'error')) {
    throw new Error('请先修复发布候选文件中的 SEO 错误。');
  }
  for (const entry of [...report.geo, ...report.seo]) {
    if (!entry.quote.trim() || !entry.basis.trim() || !entry.observation.trim() ||
        !/\.html?$/i.test(entry.page) || !Object.hasOwn(files, entry.page) ||
        !String(files[entry.page]).includes(entry.quote)) {
      throw new Error('复核证据须引用本版页面原文，并给出依据与实测结果：' + entry.page);
    }
  }
  if (!report.reviewer.trim()) throw new Error('请记录独立复核人。');
  for (const entry of report.seo) {
    if (decision !== 'approved' || entry.indexing !== 'index') continue;
    const markup = String(files[entry.page]).replace(/<!--[\s\S]*?-->|<(script|style|template)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, '');
    for (const [tag] of markup.matchAll(/<meta\b(?:[^>"']|"[^"]*"|'[^']*')*>/gi)) {
      const {name = '', content = ''} = attributes(tag);
      if (/^(robots|googlebot|bingbot)$/i.test(name.trim()) && /(?:^|[,\s])(?:noindex|none)(?:$|[,\s])/i.test(content)) {
        throw new Error('预期可收录的发布页含 noindex 指令：' + entry.page);
      }
    }
  }
}
