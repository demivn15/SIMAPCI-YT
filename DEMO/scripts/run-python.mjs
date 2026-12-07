// Ejecuta un script de Python con el entorno virtual del repositorio y la raíz como cwd.
// Uso: node scripts/run-python.mjs <ruta relativa a DEMO/> [args...]
import { spawnSync } from 'node:child_process';
import { existsSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const demoDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const repoRoot = path.resolve(demoDir, '..');

export function pythonExecutable() {
  if (process.env.PYTHON) return process.env.PYTHON;
  const candidates = [
    path.join(repoRoot, 'venv', 'Scripts', 'python.exe'),
    path.join(repoRoot, 'venv', 'bin', 'python'),
    path.join(repoRoot, '.venv', 'Scripts', 'python.exe'),
    path.join(repoRoot, '.venv', 'bin', 'python'),
  ];
  return candidates.find((candidate) => existsSync(candidate)) ?? 'python';
}

export function runPython(args, options = {}) {
  return spawnSync(pythonExecutable(), args, {
    cwd: repoRoot,
    encoding: 'utf8',
    env: { ...process.env, PYTHONIOENCODING: 'utf-8', PYTHONUTF8: '1', ...(options.env ?? {}) },
    stdio: options.stdio ?? 'inherit',
    maxBuffer: 64 * 1024 * 1024,
  });
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const [script, ...rest] = process.argv.slice(2);
  const result = runPython([path.join('DEMO', script), ...rest]);
  process.exit(result.status ?? 1);
}
