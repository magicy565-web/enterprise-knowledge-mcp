import { createServer } from 'node:net';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join, resolve } from 'node:path';
import { createRuntime } from './runtime.mjs';
import { runBuyerAudit } from './buyer-audit-worker.mjs';
const digest = value => createHash('sha256').update(value).digest('hex');
{
  const [root,id,version]=process.argv.slice(2);
  const key='maus-geo-'+digest(resolve(root)+'/'+id+'/'+version).slice(0,32);
  const socket=process.platform==='win32'?'\\\\.\\pipe\\'+key:join(tmpdir(),key+'.sock');
  const lock=createServer(client=>client.end());
  try {
    await new Promise((ok,fail)=>{lock.once('error',fail);lock.listen(socket,ok);});

    const rt=createRuntime(root);
    try { await runBuyerAudit(root,rt,id,Number(version)); } finally {rt.close();}
  } catch(e) {if(e.code!=='EADDRINUSE') throw e;}
  finally {if(lock.listening) lock.close();}
}
