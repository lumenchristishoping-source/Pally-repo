import http from 'node:http';
import path from 'node:path';
import { execFile } from 'node:child_process';
import fs from 'node:fs/promises';

const TOKEN = process.env.PALLY_TOKEN || '';
const PORT = Number(process.env.PORT || 8000);
const ROOT = '/workspaces/Pally-repo';

function authorised(req, url) {
  if (!TOKEN) return false;
  const raw = [req.headers.authorization, req.headers['x-api-key'], req.headers['x-auth-token'], req.headers['api-key'], url.searchParams.get('token')]
    .filter(Boolean).map((v) => String(v));
  return raw.some((v) => v === TOKEN || v === 'Bearer ' + TOKEN || v.replace(/^Bearer\s+/i, '').trim() === TOKEN);
}

function sh(command, timeoutMs) {
  return new Promise((resolve) => {
    execFile('bash', ['-lc', command], { cwd: ROOT, timeout: timeoutMs || 60000, maxBuffer: 20 * 1024 * 1024 },
      (err, stdout, stderr) => resolve({ code: err ? (typeof err.code === 'number' ? err.code : 1) : 0, stdout: stdout || '', stderr: stderr || '' }));
  });
}

const tools = [
  { name: 'run', description: 'Run a bash command in the codespace.', inputSchema: { type: 'object', properties: { command: { type: 'string' }, timeout_ms: { type: 'number' } }, required: ['command'] } },
  { name: 'read_file', description: 'Read a text file.', inputSchema: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] } },
  { name: 'write_file', description: 'Write a text file, creating folders.', inputSchema: { type: 'object', properties: { path: { type: 'string' }, content: { type: 'string' } }, required: ['path', 'content'] } },
  { name: 'list_dir', description: 'List a directory.', inputSchema: { type: 'object', properties: { path: { type: 'string' } }, required: ['path'] } }
];

async function callTool(name, args) {
  if (name === 'run') {
    const r = await sh(args.command, args.timeout_ms);
    return 'exit ' + r.code + '\n' + r.stdout + (r.stderr ? '\n[stderr]\n' + r.stderr : '');
  }
  if (name === 'read_file') return await fs.readFile(args.path, 'utf8');
  if (name === 'write_file') { await fs.mkdir(path.dirname(args.path), { recursive: true }); await fs.writeFile(args.path, args.content, 'utf8'); return 'written ' + args.path; }
  if (name === 'list_dir') { const e = await fs.readdir(args.path, { withFileTypes: true }); return e.map((d) => (d.isDirectory() ? d.name + '/' : d.name)).join('\n'); }
  throw new Error('unknown tool ' + name);
}

async function handle(msg) {
  const id = msg.id;
  if (msg.method === 'initialize') return { jsonrpc: '2.0', id, result: { protocolVersion: '2025-06-18', capabilities: { tools: {} }, serverInfo: { name: 'pally-box', version: '1.1.0' } } };
  if (msg.method === 'ping') return { jsonrpc: '2.0', id, result: {} };
  if (msg.method === 'tools/list') return { jsonrpc: '2.0', id, result: { tools } };
  if (msg.method === 'tools/call') {
    try {
      const text = await callTool(msg.params && msg.params.name, (msg.params && msg.params.arguments) || {});
      return { jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: String(text) }] } };
    } catch (e) {
      return { jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: 'error: ' + e.message }], isError: true } };
    }
  }
  return { jsonrpc: '2.0', id, error: { code: -32601, message: 'method not found: ' + msg.method } };
}

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost');
  if (url.pathname === '/health') { res.writeHead(200, { 'content-type': 'application/json' }); res.end(JSON.stringify({ up: true, tokenSet: Boolean(TOKEN), tools: tools.map((t) => t.name) })); return; }
  if (!authorised(req, url)) { res.writeHead(401, { 'content-type': 'text/plain' }); res.end('unauthorized'); return; }
  if (req.method === 'GET') { res.writeHead(200, { 'content-type': 'text/plain' }); res.end('pally-box up'); return; }
  if (req.method !== 'POST') { res.writeHead(405); res.end(); return; }
  let body = '';
  req.on('data', (c) => { body += c; });
  req.on('end', async () => {
    let payload;
    try { payload = JSON.parse(body); } catch { res.writeHead(400); res.end('bad json'); return; }
    const batch = Array.isArray(payload) ? payload : [payload];
    const out = [];
    for (const msg of batch) { if (msg.id === undefined || msg.id === null) continue; out.push(await handle(msg)); }
    if (out.length === 0) { res.writeHead(202); res.end(); return; }
    res.writeHead(200, { 'content-type': 'application/json' });
    res.end(JSON.stringify(Array.isArray(payload) ? out : out[0]));
  });
});

server.listen(PORT, '0.0.0.0', () => console.log('pally-box listening on ' + PORT));
