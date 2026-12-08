import type { Locator, Page } from '@playwright/test';
import { expect, type Demo } from './demo';
import { API_URL } from '../../playwright.config';

// Swagger UI de FastAPI (backend real). Solo se amplía la página para que se lea en el video;
// las peticiones son las de Swagger, sin interceptar ni modificar nada.
const SWAGGER_ZOOM = 1.3;

export class Swagger {
  constructor(private readonly page: Page, private readonly demo: Demo) {}

  async open() {
    await this.page.goto(`${API_URL}/docs`);
    await expect(this.page.locator('.opblock').first()).toBeVisible();
    await this.page.addStyleTag({
      content: `html { zoom: ${SWAGGER_ZOOM}; }
        .swagger-ui .microlight, .swagger-ui textarea.body-param__text { font-size: 15px !important; line-height: 1.45 !important; }
        .swagger-ui .opblock-body pre.microlight { max-height: 420px; }`,
    });
  }

  operation(method: string, path: string): Locator {
    return this.page.locator(`.opblock-${method.toLowerCase()}`).filter({
      has: this.page.locator('.opblock-summary-path', { hasText: new RegExp(`^${path.replace(/[{}]/g, '\\$&')}$`) }),
    });
  }

  /** Abre la operación y pulsa «Try it out». */
  async tryOut(op: Locator) {
    await op.scrollIntoViewIfNeeded();
    await this.demo.click(op.locator('.opblock-summary'));
    await this.demo.click(op.getByRole('button', { name: 'Try it out' }));
  }

  async body(op: Locator, json: string) {
    const textarea = op.locator('textarea.body-param__text');
    await this.demo.click(textarea);
    await textarea.fill(json);
    await this.demo.pause(500);
  }

  async param(op: Locator, name: string, value: string) {
    const input = op.locator(`tr[data-param-name="${name}"] input`);
    await this.demo.click(input);
    await input.fill(value);
  }

  /** Pulsa «Execute» y devuelve el código y el cuerpo que muestra Swagger. */
  async execute(op: Locator): Promise<{ code: string; body: Locator }> {
    await this.demo.click(op.getByRole('button', { name: 'Execute' }));
    const live = op.locator('.live-responses-table');
    const code = live.locator('.response .response-col_status').first();
    await expect(code).toHaveText(/\d{3}/);
    const body = live.locator('.response-col_description .microlight, .response-col_description pre').first();
    await expect(body).toBeVisible();
    // Se muestra el cuerpo de la respuesta (no el bloque curl)
    await body.scrollIntoViewIfNeeded();
    await this.page.mouse.wheel(0, 120);
    return { code: (await code.innerText()).trim(), body };
  }

  /** Inicia sesión con POST /api/v1/auth/login: la respuesta deja la cookie HttpOnly. */
  async login(username: string, password: string) {
    const op = this.operation('post', '/api/v1/auth/login');
    await this.tryOut(op);
    await this.body(op, JSON.stringify({ username, password }, null, 2));
    const { code, body } = await this.execute(op);
    expect(code).toBe('200');
    await expect(body).toContainText('Login successful');
    await this.demo.pause(1200);
    // Se cierra para que la siguiente operación quede a la vista
    await op.locator('.opblock-summary').click();
  }
}
