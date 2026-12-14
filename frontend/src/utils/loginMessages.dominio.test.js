/**
 * CA02 (PR-HU01-01 CP-05): un correo que no es institucional tiene su propio mensaje y no se
 * confunde con una cuenta desactivada, que también responde 403.
 */
import { describe, expect, it } from 'vitest';
import { LOGIN_ERROR_MESSAGES, getLoginErrorMessage } from './loginMessages';

const error = (status, data) => ({ response: { status, data } });

describe('Mensaje del login para un correo no institucional', () => {
  it('un 403 con el código non_institutional_email muestra su mensaje', () => {
    const mensaje = getLoginErrorMessage(
      error(403, { detail: { code: 'non_institutional_email', message: 'Solo se aceptan correos institucionales.' } }),
    );
    expect(mensaje).toBe(LOGIN_ERROR_MESSAGES.nonInstitutionalEmail);
    expect(mensaje).not.toContain('Solo se aceptan correos institucionales.');
  });

  it('un 403 sin ese código sigue siendo una cuenta desactivada', () => {
    expect(getLoginErrorMessage(error(403, { detail: 'La cuenta está desactivada.' }))).toBe(
      LOGIN_ERROR_MESSAGES.inactiveAccount,
    );
    expect(getLoginErrorMessage(error(403))).toBe(LOGIN_ERROR_MESSAGES.inactiveAccount);
  });
});
