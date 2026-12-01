import { Component, OnInit, inject, signal } from '@angular/core';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  FormBuilder, FormGroup, ReactiveFormsModule, Validators,
} from '@angular/forms';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';
import { MatButtonModule } from '@angular/material/button';
import { MatButtonToggleModule } from '@angular/material/button-toggle';
import { MatDatepickerModule } from '@angular/material/datepicker';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatSnackBar, MatSnackBarModule } from '@angular/material/snack-bar';
import { provideNativeDateAdapter } from '@angular/material/core';
import { NgxMaskDirective } from 'ngx-mask';
import { format } from 'date-fns';

import { InvestmentService } from '../../../../core/services/investment.service';
import {
  INVESTMENT_KIND_LABELS,
  InvestmentCategory,
  InvestmentCreate,
  InvestmentKind,
} from '../../../../core/models';
import { parseAmount } from '../../../../shared/utils/amount';

@Component({
  selector: 'app-investment-form',
  standalone: true,
  imports: [
    RouterLink, ReactiveFormsModule,
    MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule,
    MatButtonToggleModule, MatDatepickerModule,
    MatProgressSpinnerModule, MatSnackBarModule, NgxMaskDirective,
  ],
  providers: [provideNativeDateAdapter()],
  template: `
    <div class="page-header">
      <h1>{{ isEditing() ? 'Editar Investimento' : 'Novo Investimento' }}</h1>
    </div>

    @if (loadingData()) {
      <div class="loading"><mat-spinner diameter="40" /></div>
    } @else {
      <form [formGroup]="form" (ngSubmit)="onSubmit()" class="investment-form">
        <div class="kind-field">
          <mat-button-toggle-group formControlName="kind" hideSingleSelectionIndicator aria-label="Tipo">
            @for (kind of kinds; track kind) {
              <mat-button-toggle [value]="kind">{{ kindLabels[kind] }}</mat-button-toggle>
            }
          </mat-button-toggle-group>
          <span class="kind-hint">
            {{ form.get('kind')?.value === 'resgate'
              ? 'O valor volta para o Saldo Livre do mês.'
              : 'O valor sai do Saldo Livre do mês, sem virar despesa.' }}
          </span>
        </div>

        <mat-form-field appearance="outline" class="full-width">
          <mat-label>Descrição</mat-label>
          <input matInput formControlName="description" />
          @if (form.get('description')?.hasError('required')) {
            <mat-error>Descrição é obrigatória</mat-error>
          }
        </mat-form-field>

        <div class="row">
          <mat-form-field appearance="outline" class="half-width">
            <mat-label>Valor (R$)</mat-label>
            <input matInput formControlName="amount"
              mask="separator.2" thousandSeparator="." decimalMarker="," prefix="R$ " />
            @if (form.get('amount')?.hasError('required')) {
              <mat-error>Valor é obrigatório</mat-error>
            }
          </mat-form-field>

          <mat-form-field appearance="outline" class="half-width">
            <mat-label>Data</mat-label>
            <input matInput [matDatepicker]="picker" formControlName="date" />
            <mat-datepicker-toggle matIconSuffix [for]="picker" />
            <mat-datepicker #picker />
          </mat-form-field>
        </div>

        <mat-form-field appearance="outline" class="full-width">
          <mat-label>Categoria</mat-label>
          <mat-select formControlName="category">
            <mat-option [value]="null">Nenhuma</mat-option>
            @for (cat of categories(); track cat.id) {
              <mat-option [value]="cat.id">{{ cat.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>

        <mat-form-field appearance="outline" class="full-width">
          <mat-label>Observações</mat-label>
          <textarea matInput formControlName="notes" rows="3"></textarea>
        </mat-form-field>

        <div class="form-actions">
          <a mat-button routerLink="/investments">Cancelar</a>
          <button mat-flat-button type="submit" [disabled]="form.invalid || saving()">
            @if (saving()) { <mat-spinner diameter="20" /> }
            @else { {{ isEditing() ? 'Salvar' : 'Criar' }} }
          </button>
        </div>
      </form>
    }
  `,
  styles: `
    .investment-form { max-width: 600px; }
    .full-width { width: 100%; }
    .row { display: flex; gap: 16px; }
    .half-width { flex: 1; }
    .kind-field { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; margin-bottom: 20px; }
    .kind-hint { font-size: 0.8rem; color: var(--mat-sys-on-surface-variant); }
    .form-actions { display: flex; gap: 12px; justify-content: flex-end; margin-top: 16px; }
    .loading { display: flex; justify-content: center; padding: 48px; }
    .page-header h1 { margin: 0 0 24px; font-size: 1.5rem; }
  `,
})
export class InvestmentForm implements OnInit {
  private readonly fb = inject(FormBuilder);
  private readonly route = inject(ActivatedRoute);
  private readonly router = inject(Router);
  private readonly investmentService = inject(InvestmentService);
  private readonly snackBar = inject(MatSnackBar);

  readonly kinds: InvestmentKind[] = ['aporte', 'resgate'];
  readonly kindLabels = INVESTMENT_KIND_LABELS;

  categories = signal<InvestmentCategory[]>([]);
  isEditing = signal(false);
  loadingData = signal(true);
  saving = signal(false);
  private investmentId = '';

  form: FormGroup = this.fb.group({
    kind: ['aporte' as InvestmentKind, Validators.required],
    description: ['', Validators.required],
    amount: ['', Validators.required],
    date: [new Date(), Validators.required],
    category: [null],
    notes: [''],
  });

  ngOnInit(): void {
    this.investmentService.listCategories().subscribe((cats) => this.categories.set(cats));

    const id = this.route.snapshot.paramMap.get('id');
    if (id) {
      this.isEditing.set(true);
      this.investmentId = id;
      this.investmentService.get(id).subscribe({
        next: (investment) => {
          this.form.patchValue({
            kind: investment.kind,
            description: investment.description,
            amount: investment.amount,
            date: new Date(investment.date + 'T00:00:00'),
            category: investment.category,
            notes: investment.notes,
          });
          this.loadingData.set(false);
        },
        error: () => {
          this.snackBar.open('Investimento não encontrado', 'OK', { duration: 3000 });
          this.router.navigate(['/investments']);
        },
      });
    } else {
      this.loadingData.set(false);
    }
  }

  onSubmit(): void {
    if (this.form.invalid) return;
    this.saving.set(true);
    const val = this.form.value;
    const data: InvestmentCreate = {
      kind: val.kind,
      description: val.description,
      amount: parseAmount(val.amount),
      date: format(val.date, 'yyyy-MM-dd'),
      category: val.category || null,
      notes: val.notes || '',
    };

    const request$ = this.isEditing()
      ? this.investmentService.update(this.investmentId, data)
      : this.investmentService.create(data);

    request$.subscribe({
      next: () => {
        this.snackBar.open(
          this.isEditing() ? 'Investimento atualizado!' : 'Investimento criado!', 'OK', { duration: 3000 }
        );
        this.router.navigate(['/investments']);
      },
      error: (err) => {
        this.saving.set(false);
        const message = err?.error?.amount?.[0] || err?.error?.detail || 'Erro ao salvar investimento.';
        this.snackBar.open(message, 'OK', { duration: 5000 });
      },
    });
  }
}
