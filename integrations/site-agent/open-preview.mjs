// Reopen the immutable site-agent preview outside the short-lived MCP stdio process tree.
import { dirname, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';

const [entry, project, revision, sourceHash] = process.argv.slice(2);
const moduleAt = file => pathToFileURL(resolve(dirname(entry), file)).href;
const { createRuntime } = await import(moduleAt('runtime.mjs'));
const { siteProjectsDirectory } = await import(moduleAt('project-directory.mjs'));
const { previewUrl } = await import(moduleAt('preview.mjs'));
const root = siteProjectsDirectory();
const runtime = createRuntime(root);
try {
  const state = runtime.getProject({ projectId: project });
  if (state.preview?.previewRevision !== Number(revision) || state.preview.sourceHash !== sourceHash) {
    throw new Error('Preview changed before the listener could be opened.');
  }
  console.log(await previewUrl(root, project, Number(revision), state));
} finally {
  runtime.close();
}
