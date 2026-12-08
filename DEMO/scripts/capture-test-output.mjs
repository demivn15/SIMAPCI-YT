// Corre las suites reales y guarda su salida en build/test-output/ para la escena 13:
//   - backend:  pytest -q            (raíz del repositorio)
//   - frontend: npx vitest run       (frontend/)
// La salida no se edita. Lo único que se cambia es la ruta de la carpeta personal del usuario
// por «~», para no mostrar el nombre de la cuenta local en el video.
import { spawnSync } from 'node:child_process';
import { closeSync, mkdirSync, openSync, readFileSync, writeFileSync } from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { repoRoot, runPython } from './run-python.mjs';

const demoDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const outputDir = path.join(demoDir, 'build', 'test-output');

const ANSI = /\u001b\[[0-9;]*[A-Za-z]/g;

export function redactHome(text) {
  const home = os.homedir();
  const variants = [home, home.replaceAll('\\', '/'), home.replaceAll('\\', '\\\\')];
  return variants.reduce((out, variant) => out.split(variant).join('~'), text.replace(ANSI, ''));
}

export function saveOutput(name, text) {
  mkdirSync(outputDir, { recursive: true });
  writeFileSync(path.join(outputDir, name), redactHome(text));
}

/**
 * Ejecuta el comando con stdout y stderr apuntando al mismo archivo, como en una terminal:
 * así la salida queda en el orden real en que se escribió.
 */
function runToFile(name, run) {
  mkdirSync(outputDir, { recursive: true });
  const file = path.join(outputDir, name);
  const fd = openSync(file, 'w');
  let status;
  try {
    status = run(['ignore', fd, fd]).status;
  } finally {
    closeSync(fd);
  }
  writeFileSync(file, redactHome(readFileSync(file, 'utf8')));
  return status;
}

function captureBackend() {
  console.log('> pytest -q');
  return runToFile('pytest.txt', (stdio) => runPython(['-m', 'pytest', '-q'], { stdio, env: { NO_COLOR: '1' } }));
}

function captureFrontend() {
  console.log('> npx vitest run');
  return runToFile('vitest.txt', (stdio) =>
    spawnSync('npx vitest run', {
      cwd: path.join(repoRoot, 'frontend'),
      shell: true,
      stdio,
      env: { ...process.env, NO_COLOR: '1', FORCE_COLOR: '0' },
    }),
  );
}

export function captureTestOutput() {
  const backend = captureBackend();
  const frontend = captureFrontend();
  const report = { backend, frontend };
  console.log(`pytest: código ${backend} · vitest: código ${frontend}`);
  if (backend !== 0 || frontend !== 0) {
    console.warn('AVISO: alguna suite falló; la escena 13 lo mostrará tal cual.');
  }
  return report;
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  captureTestOutput();
}
