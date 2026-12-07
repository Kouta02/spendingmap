import { Injectable, inject } from '@angular/core';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Observable } from 'rxjs';
import {
  CryptoQuote,
  Investment,
  InvestmentCreate,
  InvestmentFilters,
  InvestmentCategory,
  InvestmentCategoryCreate,
  InvestmentTotals,
} from '../models';
import { environment } from '../../../environments/environment';

@Injectable({ providedIn: 'root' })
export class InvestmentService {
  private readonly http = inject(HttpClient);
  private readonly baseUrl = `${environment.apiUrl}/investments/`;

  list(filters?: InvestmentFilters): Observable<Investment[]> {
    let params = new HttpParams();
    if (filters) {
      Object.entries(filters).forEach(([key, value]) => {
        if (value) params = params.set(key, value);
      });
    }
    return this.http.get<Investment[]>(this.baseUrl, { params });
  }

  get(id: string): Observable<Investment> {
    return this.http.get<Investment>(`${this.baseUrl}${id}/`);
  }

  create(data: InvestmentCreate): Observable<Investment> {
    return this.http.post<Investment>(this.baseUrl, data);
  }

  update(id: string, data: InvestmentCreate): Observable<Investment> {
    return this.http.put<Investment>(`${this.baseUrl}${id}/`, data);
  }

  delete(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}${id}/`);
  }

  /** Investido no mês financeiro e total guardado até ele. */
  totals(month: string): Observable<InvestmentTotals> {
    const params = new HttpParams().set('month', month);
    return this.http.get<InvestmentTotals>(`${this.baseUrl}totals/`, { params });
  }

  /** Cotação atual, em R$, das criptomoedas suportadas. */
  cryptoQuotes(): Observable<CryptoQuote[]> {
    return this.http.get<CryptoQuote[]>(`${this.baseUrl}crypto-quotes/`);
  }

  // Categorias de investimento
  listCategories(): Observable<InvestmentCategory[]> {
    return this.http.get<InvestmentCategory[]>(`${this.baseUrl}categories/`);
  }

  getCategory(id: string): Observable<InvestmentCategory> {
    return this.http.get<InvestmentCategory>(`${this.baseUrl}categories/${id}/`);
  }

  createCategory(data: InvestmentCategoryCreate): Observable<InvestmentCategory> {
    return this.http.post<InvestmentCategory>(`${this.baseUrl}categories/`, data);
  }

  updateCategory(id: string, data: InvestmentCategoryCreate): Observable<InvestmentCategory> {
    return this.http.put<InvestmentCategory>(`${this.baseUrl}categories/${id}/`, data);
  }

  deleteCategory(id: string): Observable<void> {
    return this.http.delete<void>(`${this.baseUrl}categories/${id}/`);
  }
}
