// The single definition of "done". Used by the git pre-commit hook and the Claude Code Stop hook.
import { existsSync, readFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';

export function planSteps(cwd, mode) {
  if (mode === 'stop') return ['lint', 'typecheck', 'test'];
  const db = existsSync(join(cwd, 'supabase')) ? ['test:db'] : [];
  return ['lint', 'typecheck', 'test', ...db, 'build'];
}

function readScripts(cwd) {
  try {
    return JSON.parse(readFileSync(join(cwd, 'package.json'), 'utf8')).scripts ?? {};
  } catch {
    return {};
  }
}

export function runChecks(cwd, mode) {
  const scripts = readScripts(cwd);
  for (const step of planSteps(cwd, mode)) {
    if (!scripts[step]) {
      console.error(`check failed: package.json has no "${step}" script`);
      return { ok: false, failed: step };
    }
    // Output goes to stderr so the Stop hook can show it to the agent.
    const { status } = spawnSync(`npm run ${step}`, { cwd, shell: true, stdio: ['ignore', 2, 2] });
    if (status !== 0) {
      console.error(`check failed at: ${step}`);
      return { ok: false, failed: step };
    }
  }
  return { ok: true, failed: null };
}

function main() {
  if (!process.argv.includes('--stop-hook')) {
    process.exit(runChecks(process.cwd(), 'full').ok ? 0 : 1);
  }
  const cwd = process.env.CLAUDE_PROJECT_DIR || process.cwd();
  let input = {};
  try {
    input = JSON.parse(readFileSync(0, 'utf8'));
  } catch {
    // no hook input: treat as a first stop
  }
  // Already blocked once: let the agent stop, otherwise it loops forever.
  if (input.stop_hook_active) process.exit(0);
  // Nothing changed (a chat answer): nothing to check.
  const git = spawnSync('git', ['status', '--porcelain'], { cwd, encoding: 'utf8' });
  if (git.status === 0 && git.stdout.trim() === '') process.exit(0);
  process.exit(runChecks(cwd, 'stop').ok ? 0 : 2);
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) main();
