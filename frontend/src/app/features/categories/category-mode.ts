import { inject } from '@angular/core';
import { Observable } from 'rxjs';

import { IncomeService } from '../../core/services/income.service';
import { InvestmentService } from '../../core/services/investment.service';
import { IncomeCategory, IncomeCategoryCreate } from '../../core/models';

/** Conjuntos de categorias gerenciados em Configurações → Categorias. */
export type CategoryMode = 'expense' | 'income' | 'investment';

/** Modos de lista plana (sem hierarquia): tudo menos despesas. */
export type FlatCategoryMode = Exclude<CategoryMode, 'expense'>;

export const CATEGORY_MODES: { value: CategoryMode; label: string; singular: string }[] = [
  { value: 'expense', label: 'Despesas', singular: 'despesa' },
  { value: 'income', label: 'Receitas', singular: 'receita' },
  { value: 'investment', label: 'Investimentos', singular: 'investimento' },
];

/** Lê o modo de um query param (`?type=`); o padrão é despesas. */
export function parseCategoryMode(value: string | null): CategoryMode {
  return CATEGORY_MODES.find((mode) => mode.value === value)?.value ?? 'expense';
}

/**
 * Categoria dos modos planos. As de investimento podem ter um nível de
 * subcategoria (`parent`), que a API já devolve logo abaixo da categoria pai.
 */
export type FlatCategory = IncomeCategory & { parent?: string | null };

/** CRUD de categorias planas, igual para receitas e investimentos. */
export interface FlatCategoryApi {
  listCategories(): Observable<FlatCategory[]>;
  getCategory(id: string): Observable<IncomeCategory>;
  createCategory(data: IncomeCategoryCreate): Observable<IncomeCategory>;
  updateCategory(id: string, data: IncomeCategoryCreate): Observable<IncomeCategory>;
  deleteCategory(id: string): Observable<void>;
}

/** Serviço de cada modo plano. Chamar em contexto de injeção (inicializador de campo). */
export function injectFlatCategoryApis(): Record<FlatCategoryMode, FlatCategoryApi> {
  return {
    income: inject(IncomeService),
    investment: inject(InvestmentService),
  };
}
