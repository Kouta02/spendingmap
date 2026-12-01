/** Converte o valor de um campo monetário (máscara pt-BR, ex.: "1.234,56") em número. */
export function parseAmount(value: unknown): number {
  if (typeof value === 'number') return value;
  const str = String(value);
  if (str.includes(',')) {
    return parseFloat(str.replace(/\./g, '').replace(',', '.'));
  }
  return parseFloat(str);
}
