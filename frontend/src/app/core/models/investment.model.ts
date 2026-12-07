import { IncomeCategory, IncomeCategoryCreate } from './income.model';

/**
 * Categoria de investimento: mesmo formato das de receita, mais um nível
 * opcional de subcategoria. Subcategoria com `crypto_code` é uma criptomoeda
 * cujo valor acompanha a cotação.
 */
export interface InvestmentCategory extends IncomeCategory {
  parent: string | null;
  crypto_code: string;
}
export type InvestmentCategoryCreate = IncomeCategoryCreate;

/** Cotação atual de uma criptomoeda, em R$. */
export interface CryptoQuote {
  code: string;
  price: string;
  fetched_at: string;
}

/** Aporte tira o valor do Saldo Livre; resgate devolve. */
export type InvestmentKind = 'aporte' | 'resgate';

export const INVESTMENT_KIND_LABELS: Record<InvestmentKind, string> = {
  aporte: 'Aporte',
  resgate: 'Resgate',
};

export interface Investment {
  id: string;
  description: string;
  amount: number;
  kind: InvestmentKind;
  date: string;
  category: string | null;
  category_name: string | null;
  /** Unidades da criptomoeda; null fora de categoria de criptomoeda. */
  quantity: string | null;
  crypto_code: string;
  /** Quanto a quantidade vale agora, em R$; null sem cotação ou fora de cripto. */
  current_value: string | null;
  notes: string;
  created_at: string;
  updated_at: string;
}

export interface InvestmentCreate {
  description: string;
  amount: number;
  kind: InvestmentKind;
  date: string;
  category?: string | null;
  quantity?: string | null;
  notes?: string;
}

export interface InvestmentFilters {
  month?: string;
  category?: string;
  kind?: string;
  ordering?: string;
}

/**
 * `month_total`: aportes − resgates do mês, pelo valor lançado.
 * `accumulated_total`: total guardado até o mês, com as criptomoedas pela cotação atual.
 */
export interface InvestmentTotals {
  month: string;
  month_total: string;
  accumulated_total: string;
}
