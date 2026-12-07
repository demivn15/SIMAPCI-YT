/**
 * Límite de intentos del inicio de sesión (despliegue): nginx responde 429 cuando una misma
 * dirección prueba contraseñas demasiado seguido. La pantalla lo explica con un mensaje propio.
 */
import { describe, expect, it } from 'vitest';
import { LOGIN_ERROR_MESSAGES, getLoginErrorMessage } from './loginMessages';

describe('Límite de intentos de inicio de sesión', () => {
  it('un 429 pide esperar, sin decir si la contraseña era correcta', () => {
    const mensaje = getLoginErrorMessage({ response: { status: 429 } });

    expect(mensaje).toBe(LOGIN_ERROR_MESSAGES.tooManyAttempts);
    expect(mensaje).not.toMatch(/incorrect/i);
  });

  it('los demás códigos siguen igual', () => {
    expect(getLoginErrorMessage({ response: { status: 401 } })).toBe(LOGIN_ERROR_MESSAGES.invalidCredentials);
    expect(getLoginErrorMessage({ response: { status: 503 } })).toBe(LOGIN_ERROR_MESSAGES.serviceUnavailable);
  });
});
