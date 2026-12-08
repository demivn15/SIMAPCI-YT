// npm run demo: genera el video de principio a fin.
//   1. Comprueba que el backend y el frontend responden.
//   2. Deja la base en un estado conocido (prepare_demo_db.py) y genera el PDF de la escena 7.
//   3. Corre pytest y vitest y guarda su salida (escena 13). Con --skip-unit reutiliza la anterior.
//   4. Corre las escenas 00–12 con Playwright y guarda su salida (también para la escena 13).
//   5. Corre las escenas 13 y 14.
//   6. Une los clips en SIMAPCI-demo.mp4 (build-video.mjs).
import { spawn } from 'node:child_process';
import { existsSync, rmSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { runPython } from './run-python.mjs';
import { captureTestOutput, outputDir, saveOutput } from './capture-test-output.mjs';
import { buildVideo } from './build-video.mjs';

const demoDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const buildDir = path.join(demoDir, 'build');
const FRONTEND_URL = process.env.DEMO_FRONTEND_URL ?? 'http://localhost:5173';
const API_URL = process.env.DEMO_API_URL ?? 'http://localhost:8000';
const skipUnit = process.argv.includes('--skip-unit');

function step(title) {
  console.log(`\n=== ${title}`);
}

async function checkService(name, url) {
  try {
    const response = await fetch(url);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
  } catch (error) {
    throw new Error(`${name} no responde en ${url} (${error.message}). Levántalo antes (ver DEMO/README.md).`);
  }
}

/**
 * La escena 5 depende de Crossref en vivo y el backend lo espera 5 s como máximo
 * (INTEGRATIONS_TIMEOUT_SECONDS). Si ahora no responde a tiempo, se aborta antes de grabar.
 */
async function checkCrossref(attempts = 3) {
  const url = 'https://api.crossref.org/works/10.1038/nature14539';
  for (let i = 1; i <= attempts; i += 1) {
    const started = Date.now();
    try {
      const response = await fetch(url, { signal: AbortSignal.timeout(4000) });
      if (response.ok) {
        console.log(`Crossref responde en ${((Date.now() - started) / 1000).toFixed(1)} s`);
        return;
      }
    } catch {
      // se reintenta
    }
    console.log(`Crossref no respondió a tiempo (intento ${i} de ${attempts})`);
  }
  throw new Error('Crossref no responde en menos de 4 s: la escena 5 fallaría. Inténtalo más tarde.');
}

function python(script) {
  const result = runPython([path.join('DEMO', 'scripts', script)]);
  if (result.status !== 0) throw new Error(`Falló ${script}`);
}

/** Corre Playwright con los filtros dados; muestra la salida y la devuelve. */
function playwright(filters) {
  const cli = path.join(demoDir, 'node_modules', '@playwright', 'test', 'cli.js');
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [cli, 'test', ...filters], {
      cwd: demoDir,
      env: { ...process.env, FORCE_COLOR: '0' },
    });
    let output = '';
    for (const stream of [child.stdout, child.stderr]) {
      stream.on('data', (chunk) => {
        output += chunk;
        process.stdout.write(chunk);
      });
    }
    child.on('close', (code) => resolve({ code, output }));
  });
}

async function main() {
  step('Servicios');
  await checkService('El frontend', FRONTEND_URL);
  await checkService('El backend', `${API_URL}/docs`);
  await checkCrossref();

  for (const dir of ['clips', 'marks', 'norm', 'state']) rmSync(path.join(buildDir, dir), { recursive: true, force: true });

  step('Base de datos en estado conocido');
  python('prepare_demo_db.py');
  python('generar_pdf_proyecto.py');

  step('Suites de backend y frontend');
  if (skipUnit && existsSync(path.join(outputDir, 'pytest.txt')) && existsSync(path.join(outputDir, 'vitest.txt'))) {
    console.log('--skip-unit: se reutiliza la salida guardada en build/test-output.');
  } else {
    captureTestOutput();
  }

  step('Escenas 00–12 (Playwright)');
  const scenes = await playwright(['0[0-9]-', '1[0-2]-']);
  saveOutput('e2e.txt', scenes.output);
  if (scenes.code !== 0) throw new Error('Falló alguna escena: revisa la salida de Playwright.');

  step('Escenas 13–14');
  const closing = await playwright(['1[3-4]-']);
  if (closing.code !== 0) throw new Error('Falló la escena 13 o la 14.');

  step('Video');
  buildVideo();
}

main().catch((error) => {
  console.error(`\nERROR: ${error.message}`);
  process.exit(1);
});
