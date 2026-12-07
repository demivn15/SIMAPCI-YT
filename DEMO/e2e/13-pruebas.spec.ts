import { existsSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { test, expect, assetUrl, buildDir } from './support/demo';

// Salidas reales guardadas por scripts/capture-test-output.mjs (pytest y vitest) y por
// scripts/demo.mjs (la corrida de Playwright de las escenas 00–12 de este mismo video).
const outputDir = path.join(buildDir, 'test-output');

function read(name: string): string {
  const file = path.join(outputDir, name);
  if (!existsSync(file)) throw new Error(`Falta ${file}: corre «npm run demo» (o «npm run capture-tests»).`);
  return readFileSync(file, 'utf8').replace(/\r\n/g, '\n').trimEnd();
}

/** Línea de totales, copiada tal cual de la salida. */
function summary(output: string, pattern: RegExp): { text: string; ok: boolean } {
  const lines = output.split('\n').filter((line) => pattern.test(line)).map((line) => line.trim());
  const text = lines.join('\n');
  return { text, ok: !/failed|flaky/i.test(text) };
}

test('Pruebas automatizadas', async ({ demo, page }) => {
  const outputs = { backend: read('pytest.txt'), frontend: read('vitest.txt'), e2e: read('e2e.txt') };
  const totals = {
    backend: summary(outputs.backend, /\b\d+ (passed|failed)\b.* in /),
    frontend: summary(outputs.frontend, /^\s*(Test Files|Tests)\s/),
    e2e: summary(outputs.e2e, /^\s*\d+ (passed|failed|flaky|skipped)\b/),
  };
  for (const total of Object.values(totals)) expect(total.text).not.toBe('');

  await demo.card({ title: 'Pruebas automatizadas', hu: 'Requisitos no funcionales', sub: 'Salida real de las tres suites' });
  await page.goto(assetUrl('terminal.html'));
  await page.evaluate((data) => (window as any).renderOutputs(data), { outputs, totals, scrollMs: 7000 });
  await expect(page.locator('body[data-ready="true"]')).toBeVisible();
  await expect(page.locator('#t-backend span')).toContainText('passed');
  await demo.caption('Backend, frontend y E2E: la salida tal como la dieron las suites al generar este video');
  await expect(page.locator('body[data-scrolled="true"]')).toBeVisible({ timeout: 15_000 });
  await demo.pause(4500);
});
