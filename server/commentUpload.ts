import { spawn } from 'node:child_process';
import express from 'express';

export function makeCommentUploadRouter(root: string) {
  const router = express.Router();
  const readUpload = express.raw({ type: 'application/octet-stream', limit: '50mb' });
  let busy = false;

  router.post('/:action', (req, res) => {
    const action = req.params.action;
    const suffix = req.query.suffix;
    if ((action !== 'inspect' && action !== 'analyze') || (suffix !== '.csv' && suffix !== '.xlsx')) {
      res.status(400).json({ error: '请选择 CSV 或 XLSX 文件。' });
      return;
    }
    if (busy) {
      res.status(429).json({ error: '正在处理另一份评论文件，请稍后重试。' });
      return;
    }
    busy = true;

    readUpload(req, res, (error?: { status?: number }) => {
      if (error || !Buffer.isBuffer(req.body) || !req.body.length || res.destroyed) {
        busy = false;
        if (!res.destroyed) {
          res.status(error?.status === 413 ? 413 : 400).json({
            error: error?.status === 413 ? '单个文件最大支持 50 MB。' : '请选择有效且非空的评论文件。',
          });
        }
        return;
      }

      const args = ['-m', 'modules.voice.comment_upload', action, suffix];
      for (const option of ['sheet', 'column'] as const) {
        const value = req.query[option];
        if (typeof value === 'string') {
          if (value.includes('\0')) {
            busy = false;
            res.status(400).json({ error: '工作表或列名格式有误。' });
            return;
          }
          args.push(`--${option}=${value}`);
        }
      }
      const child = spawn(process.env.COMMENT_PYTHON || 'python', args, {
        cwd: root,
        timeout: 180_000,
        windowsHide: true,
      });
      const output: Buffer[] = [];
      let diagnostics = '';
      child.stdout.on('data', (chunk: Buffer) => output.push(chunk));
      child.stderr.on('data', (chunk: Buffer) => {
        diagnostics = (diagnostics + chunk.toString()).slice(-4000);
      });
      child.stdin.on('error', () => { /* The process exit reports the error. */ });
      child.on('error', (failure) => { diagnostics = failure.message; });
      const cancel = () => child.kill();
      res.once('close', cancel);
      child.once('close', (code) => {
        busy = false;
        res.off('close', cancel);
        if (res.destroyed) return;
        if (code !== 0 && code !== 64) {
          console.error('[comment upload]', diagnostics || 'Python process timed out or exited.');
          res.status(503).json({
            error: '评论分析暂时无法运行，请检查 Python 环境与 requirements-comments.txt，或拆分大文件后重试。',
          });
          return;
        }
        const payload = Buffer.concat(output);
        res.status(code === 64 ? 400 : 200).type('application/json').send(payload);
      });
      child.stdin.end(req.body);
    });
  });
  return router;
}
