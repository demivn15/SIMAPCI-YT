import { test as base, expect, type Locator, type Page } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const demoDir = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..');
const assetsDir = path.join(demoDir, 'assets');
export const buildDir = path.join(demoDir, 'build');

export function assetUrl(file: string, params: Record<string, string> = {}): string {
  const url = pathToFileURL(path.join(assetsDir, file));
  for (const [key, value] of Object.entries(params)) url.searchParams.set(key, value);
  return url.toString();
}

/** Rótulo para los subtítulos (.srt): texto y segundo en que aparece dentro del clip. */
type Cue = { at: number; text: string };

export class Demo {
  private readonly startedAt = Date.now();
  private trimStart: number | null = null;
  readonly cues: Cue[] = [];

  constructor(readonly page: Page) {}

  private elapsed(): number {
    return (Date.now() - this.startedAt) / 1000;
  }

  /** Tarjeta de título grabada en la misma página: marca también el inicio útil del clip. */
  async card(params: { title: string; hu?: string; sub?: string; eyebrow?: string }, seconds = 2) {
    await this.page.goto(assetUrl('card.html', params as Record<string, string>));
    await expect(this.page.locator('body[data-ready="true"]')).toBeVisible();
    await this.page.evaluate(() => (window as any).__demoCaption?.(''));
    // El clip empieza cuando la tarjeta ya está pintada (se quitan los cuadros en blanco iniciales)
    if (this.trimStart === null) this.trimStart = Math.max(0, this.elapsed() - 0.05);
    this.cues.push({ at: this.elapsed(), text: [params.title, params.hu].filter(Boolean).join(' · ') });
    await this.page.waitForTimeout(seconds * 1000);
  }

  /** Rótulo inferior con lo que se está demostrando. */
  async caption(text: string, position: 'bottom' | 'top' | 'side' = 'bottom') {
    await this.page.evaluate(([t, p]) => (window as any).__demoCaption?.(t, p), [text, position]);
    if (text) this.cues.push({ at: this.elapsed(), text });
  }

  async pause(ms: number) {
    await this.page.waitForTimeout(ms);
  }

  /** Mueve el cursor dibujado hasta el elemento con un recorrido visible. */
  async moveTo(locator: Locator) {
    await locator.scrollIntoViewIfNeeded();
    const box = await locator.boundingBox();
    if (!box) return;
    await this.page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 12 });
  }

  async click(locator: Locator) {
    await this.moveTo(locator);
    await locator.click();
  }

  /** Escribe como una persona (a una velocidad legible). */
  async type(locator: Locator, text: string, delay = 45) {
    await this.click(locator);
    await locator.fill('');
    await locator.pressSequentially(text, { delay });
  }

  async hover(locator: Locator, ms = 600) {
    await this.moveTo(locator);
    await this.page.waitForTimeout(ms);
  }

  /** Desplaza la página suavemente. */
  async scroll(deltaY: number, steps = 8) {
    for (let i = 0; i < steps; i += 1) {
      await this.page.mouse.wheel(0, deltaY / steps);
      await this.page.waitForTimeout(40);
    }
  }

  save(clipName: string) {
    mkdirSync(path.join(buildDir, 'marks'), { recursive: true });
    writeFileSync(
      path.join(buildDir, 'marks', `${clipName}.json`),
      JSON.stringify({ trimStart: this.trimStart ?? 0, duration: this.elapsed(), cues: this.cues }, null, 2),
    );
  }
}

type Fixtures = { demo: Demo };

export const test = base.extend<Fixtures>({
  page: async ({ page }, use) => {
    await page.addInitScript({ path: path.join(assetsDir, 'overlay.js') });
    await use(page);
  },
  demo: async ({ page }, use, testInfo) => {
    const demo = new Demo(page);
    await use(demo);
    // Clip con nombre fijo (el del archivo de la escena), para que build-video lo encuentre
    const clipName = path.basename(testInfo.file, '.spec.ts');
    demo.save(clipName);
    const video = page.video();
    await page.close();
    if (video) {
      mkdirSync(path.join(buildDir, 'clips'), { recursive: true });
      await video.saveAs(path.join(buildDir, 'clips', `${clipName}.webm`));
    }
  },
});

export { expect };
