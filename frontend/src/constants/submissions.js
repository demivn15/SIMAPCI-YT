/** Estados y origen de una obra, como los guarda el backend (app/models/product.py). */
export const STATUS_LABELS = {
  cargado: 'Pendiente de revisión',
  verificado: 'Verificada',
  rechazado: 'Rechazada',
};

export const SOURCE_LABELS = { manual: 'Registro manual', orcid: 'Importada de ORCID' };
