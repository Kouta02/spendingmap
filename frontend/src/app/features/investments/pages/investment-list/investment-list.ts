import { Component, OnInit, WritableSignal, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { FormsModule } from '@angular/forms';
import { MatTableModule } from '@angular/material/table';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatSelectModule } from '@angular/material/select';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatDialog } from '@angular/material/dialog';
import { DatePipe } from '@angular/common';

import { InvestmentService } from '../../../../core/services/investment.service';
import { MonthStateService } from '../../../../core/services/month-state.service';
import { FilterStateService } from '../../../../core/services/filter-state.service';
import {
  INVESTMENT_KIND_LABELS,
  Investment,
  InvestmentCategory,
  InvestmentFilters,
} from '../../../../core/models';
import { CurrencyBrlPipe } from '../../../../shared/pipes/currency-brl.pipe';
import {
  ConfirmDialog,
  ConfirmDialogData,
} from '../../../../shared/components/confirm-dialog/confirm-dialog';

@Component({
  selector: 'app-investment-list',
  standalone: true,
  imports: [
    RouterLink, FormsModule, DatePipe,
    MatTableModule, MatButtonModule, MatIconModule, MatSelectModule,
    MatFormFieldModule, MatTooltipModule, MatProgressSpinnerModule,
    CurrencyBrlPipe,
  ],
  template: `
    <div class="page-header">
      <h1>Investimentos</h1>
      <a mat-fab extended routerLink="/investments/new">
        <mat-icon>add</mat-icon>
        Novo Investimento
      </a>
    </div>

    <div class="filters">
      <div class="month-selector">
        <button mat-icon-button (click)="prevMonth()">
          <mat-icon>chevron_left</mat-icon>
        </button>
        <span class="month-label">{{ monthLabel() }}</span>
        <button mat-icon-button (click)="nextMonth()">
          <mat-icon>chevron_right</mat-icon>
        </button>
      </div>

      <mat-form-field appearance="outline" class="filter-field">
        <mat-label>Categoria</mat-label>
        <mat-select [ngModel]="filterCategory()" (ngModelChange)="filterCategory.set($event)"
                    (selectionChange)="loadInvestments()">
          <mat-option value="">Todas</mat-option>
          @for (cat of categories(); track cat.id) {
            <mat-option [value]="cat.id" [class.sub-option]="cat.parent">{{ cat.name }}</mat-option>
          }
        </mat-select>
      </mat-form-field>
    </div>

    @if (loading()) {
      <div class="loading">
        <mat-spinner diameter="40" />
      </div>
    } @else {
      <div class="total-bar">
        <span class="total-item">
          <span>Investido no mês:</span>
          <strong>{{ totalMonth() | currencyBrl }}</strong>
        </span>
        <span class="total-item" matTooltip="Aportes menos resgates de todas as categorias, até este mês. Criptomoedas contam pela cotação atual.">
          <span>Total guardado:</span>
          <strong>{{ accumulatedTotal() | currencyBrl }}</strong>
        </span>
      </div>

      @if (investments().length === 0) {
        <div class="empty-state">
          <mat-icon>savings</mat-icon>
          <p>Nenhum investimento encontrado para este mês.</p>
          <a mat-flat-button routerLink="/investments/new">Adicionar investimento</a>
        </div>
      } @else {
        <table mat-table [dataSource]="investments()" class="data-table">
          <ng-container matColumnDef="date">
            <th mat-header-cell *matHeaderCellDef>Data</th>
            <td mat-cell *matCellDef="let i">{{ i.date | date: 'dd/MM/yyyy' }}</td>
          </ng-container>

          <ng-container matColumnDef="description">
            <th mat-header-cell *matHeaderCellDef>Descrição</th>
            <td mat-cell *matCellDef="let i">
              {{ i.description }}
              <span class="badge" [class.resgate]="i.kind === 'resgate'">{{ kindLabel(i) }}</span>
            </td>
          </ng-container>

          <ng-container matColumnDef="category">
            <th mat-header-cell *matHeaderCellDef>Categoria</th>
            <td mat-cell *matCellDef="let i">{{ i.category_name || '—' }}</td>
          </ng-container>

          <ng-container matColumnDef="amount">
            <th mat-header-cell *matHeaderCellDef>Valor</th>
            <td mat-cell *matCellDef="let i" class="amount-cell" [class.resgate]="i.kind === 'resgate'">
              {{ signedAmount(i) | currencyBrl }}
              @if (i.quantity) {
                <span class="crypto-line">
                  {{ formatQuantity(i) }} {{ i.crypto_code }}
                  @if (i.current_value) { · vale {{ i.current_value | currencyBrl }} agora }
                </span>
              }
            </td>
          </ng-container>

          <ng-container matColumnDef="actions">
            <th mat-header-cell *matHeaderCellDef></th>
            <td mat-cell *matCellDef="let i">
              <a mat-icon-button [routerLink]="['/investments', i.id, 'edit']" matTooltip="Editar">
                <mat-icon>edit</mat-icon>
              </a>
              <button mat-icon-button (click)="confirmDelete(i)" matTooltip="Excluir" color="warn">
                <mat-icon>delete</mat-icon>
              </button>
            </td>
          </ng-container>

          <tr mat-header-row *matHeaderRowDef="displayedColumns"></tr>
          <tr mat-row *matRowDef="let row; columns: displayedColumns"></tr>
        </table>
      }
    }
  `,
  styles: `
    .page-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 24px; }
    .page-header h1 { margin: 0; font-size: 1.5rem; }
    .filters { display: flex; gap: 16px; align-items: center; flex-wrap: wrap; margin-bottom: 16px; }
    .month-selector { display: flex; align-items: center; gap: 4px; }
    .month-label { font-size: 1.1rem; font-weight: 500; min-width: 140px; text-align: center; text-transform: capitalize; }
    .filter-field { width: 180px; }
    .total-bar { display: flex; justify-content: flex-end; flex-wrap: wrap; gap: 8px 32px; padding: 12px 16px; background: var(--mat-sys-surface-container); border-radius: 8px; margin-bottom: 16px; }
    .total-item { display: flex; gap: 8px; }
    .data-table { width: 100%; }
    .amount-cell { font-weight: 500; white-space: nowrap; color: #4527a0; }
    .amount-cell.resgate { color: #00695c; }
    .crypto-line { display: block; font-size: 0.75rem; font-weight: 400; color: var(--mat-sys-on-surface-variant); }
    .sub-option { padding-left: 32px; }
    .badge { display: inline-flex; align-items: center; font-size: 0.75rem; padding: 2px 8px; border-radius: 12px; margin-left: 6px; vertical-align: middle; background: #ede7f6; color: #4527a0; }
    .badge.resgate { background: #e0f2f1; color: #00695c; }
    .loading { display: flex; justify-content: center; padding: 48px; }
    .empty-state { display: flex; flex-direction: column; align-items: center; padding: 48px; gap: 16px; color: var(--mat-sys-on-surface-variant); }
    .empty-state mat-icon { font-size: 48px; width: 48px; height: 48px; }
  `,
})
export class InvestmentList implements OnInit {
  private readonly investmentService = inject(InvestmentService);
  private readonly monthState = inject(MonthStateService);
  private readonly filterState = inject(FilterStateService);
  private readonly dialog = inject(MatDialog);

  investments = signal<Investment[]>([]);
  categories = signal<InvestmentCategory[]>([]);
  accumulatedTotal = signal(0);
  loading = signal(true);
  currentMonth = this.monthState.currentMonth;
  monthLabel = this.monthState.monthLabel;

  filterCategory = this.filterState.persistent('investments.category', '');

  displayedColumns = ['date', 'description', 'category', 'amount', 'actions'];

  ngOnInit(): void {
    this.investmentService.listCategories().subscribe((cats) => {
      this.categories.set(cats);
      this.dropOrphanFilter(this.filterCategory, cats.map((c) => c.id));
    });

    this.monthState.init().then(() => this.loadInvestments());
  }

  /** Descarta filtro restaurado que aponta para um registro que não existe mais. */
  private dropOrphanFilter(filter: WritableSignal<string>, validIds: string[]): void {
    if (filter() && !validIds.includes(filter())) {
      filter.set('');
      this.loadInvestments();
    }
  }

  loadInvestments(): void {
    this.loading.set(true);
    // Sem 'ordering': vale o padrão da API (data e ordem de lançamento, decrescentes).
    const filters: InvestmentFilters = { month: this.currentMonth() };
    if (this.filterCategory()) filters.category = this.filterCategory();

    this.investmentService.list(filters).subscribe({
      next: (investments) => { this.investments.set(investments); this.loading.set(false); },
      error: () => this.loading.set(false),
    });
    this.investmentService.totals(this.currentMonth()).subscribe((totals) => {
      this.accumulatedTotal.set(parseFloat(totals.accumulated_total));
    });
  }

  kindLabel(investment: Investment): string {
    return INVESTMENT_KIND_LABELS[investment.kind];
  }

  /** Aporte conta positivo; resgate, negativo. */
  signedAmount(investment: Investment): number {
    const amount = parseFloat(String(investment.amount));
    return investment.kind === 'resgate' ? -amount : amount;
  }

  /** Quantidade de criptomoeda no padrão pt-BR, com as 8 casas. */
  formatQuantity(investment: Investment): string {
    return Number(investment.quantity).toLocaleString('pt-BR', {
      minimumFractionDigits: 8, maximumFractionDigits: 8,
    });
  }

  totalMonth(): number {
    return this.investments().reduce((sum, i) => sum + this.signedAmount(i), 0);
  }

  prevMonth(): void {
    this.monthState.prevMonth();
    this.loadInvestments();
  }

  nextMonth(): void {
    this.monthState.nextMonth();
    this.loadInvestments();
  }

  confirmDelete(investment: Investment): void {
    const ref = this.dialog.open(ConfirmDialog, {
      data: { title: 'Excluir Investimento', message: `Deseja excluir "${investment.description}"?`, confirmText: 'Excluir' } as ConfirmDialogData,
    });
    ref.afterClosed().subscribe((confirmed) => {
      if (confirmed) this.investmentService.delete(investment.id).subscribe(() => this.loadInvestments());
    });
  }
}
