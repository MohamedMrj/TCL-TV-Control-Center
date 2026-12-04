// Temporary, single-purpose LAN file server for the controlled playback test.
// Safety: binds ONLY to the given LAN IP, serves exactly two fixed paths, accepts ONLY the TV's IP,
// supports HTTP Range (needed for video seeking), and exits automatically after the timeout.
//   node lan-test-server.js <bindIp> <tvIp> <clipPath> <seconds>
const http = require('http'), fs = require('fs');
const [bindIp, tvIp, clip, secs] = process.argv.slice(2);
if (!bindIp || !tvIp || !clip || !secs) { console.error('usage: node lan-test-server.js <bindIp> <tvIp> <clip> <seconds>'); process.exit(2); }
// <clip> may be a single file (served as /clip.mp4) or a directory (files named like name.mp4, matching ^[\w-]+\.mp4$).
const isDir = fs.statSync(clip).isDirectory();
let size = isDir ? 0 : fs.statSync(clip).size;
const page = '<!doctype html><meta name=viewport content="width=device-width"><body style="margin:0;background:#000"><video src="/clip.mp4" autoplay muted loop controls style="width:100%;height:100vh"></video>';
const srv = http.createServer((req, res) => {
  const peer = (req.socket.remoteAddress || '').replace('::ffff:', '');
  console.log(new Date().toISOString(), peer, req.method, req.url, req.headers.range || '');
  if (peer !== tvIp) { res.writeHead(403).end(); return; }
  if (req.method !== 'GET') { res.writeHead(405).end(); return; }
  req.url = req.url.split('?')[0];
  if (req.url === '/' || req.url === '/index.html') { res.writeHead(200, { 'Content-Type': 'text/html' }).end(page); return; }
  let file = clip;
  if (isDir) {
    const nm = /^\/([\w-]+\.mp4)$/.exec(req.url);
    if (!nm || !fs.existsSync(clip + require('path').sep + nm[1])) { res.writeHead(404).end(); return; }
    file = clip + require('path').sep + nm[1]; size = fs.statSync(file).size;
  } else if (req.url !== '/clip.mp4') { res.writeHead(404).end(); return; }
  const m = /^bytes=(\d*)-(\d*)$/.exec(req.headers.range || '');
  let start = 0, end = size - 1, code = 200;
  if (m) { if (m[1] !== '') start = +m[1]; if (m[2] !== '') end = Math.min(+m[2], size - 1); if (m[1] === '' && m[2] !== '') { start = Math.max(0, size - +m[2]); end = size - 1; } code = 206; }
  if (start > end || start >= size) { res.writeHead(416, { 'Content-Range': `bytes */${size}` }).end(); return; }
  const h = { 'Content-Type': 'video/mp4', 'Accept-Ranges': 'bytes', 'Content-Length': end - start + 1 };
  if (code === 206) h['Content-Range'] = `bytes ${start}-${end}/${size}`;
  res.writeHead(code, h);
  fs.createReadStream(file, { start, end }).on('error', () => res.destroy()).pipe(res);
});
srv.listen(8099, bindIp, () => console.log(`serving on http://${bindIp}:8099/ for ${secs}s, only for ${tvIp}`));
setTimeout(() => { console.log('timeout reached, shutting down'); srv.close(); process.exit(0); }, (+secs) * 1000);
