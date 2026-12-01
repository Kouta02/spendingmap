import { IncomeCategory, IncomeCategoryCreate } from './income.model';

/** Categorias de investimento são planas, com o mesmo formato das de receita. */
export type InvestmentCategory = IncomeCategory;
export type InvestmentCategoryCreate = IncomeCategoryCreate;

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
  notes?: string;
}

export interface InvestmentFilters {
  month?: string;
  category?: string;
  kind?: string;
  ordering?: string;
}

/** Totais líquidos (aportes − resgates): do mês e acumulado até ele. */
export interface InvestmentTotals {
  month: string;
  month_total: string;
  accumulated_total: string;
}
