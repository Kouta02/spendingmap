import { Component, DestroyRef, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import {
  AbstractControl, FormBuilder, FormGroup, ReactiveFormsModule, ValidationErrors, Validators,
} from '@angular/forms';
import { DatePipe } from '@angular/common';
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
import { EMPTY, Observable, catchError, debounceTime, forkJoin, map, merge, of, switchMap } from 'rxjs';

import { InvestmentService } from '../../../../core/services/investment.service';
import {
  CryptoQuote,
  INVESTMENT_KIND_LABELS,
  Investment,
  InvestmentCategory,
  InvestmentCreate,
  InvestmentKind,
} from '../../../../core/models';
import { parseAmount } from '../../../../shared/utils/amount';
import { CurrencyBrlPipe } from '../../../../shared/pipes/currency-brl.pipe';

/** A quantidade de criptomoeda precisa ser maior que zero. */
function positiveQuantity(control: AbstractControl): ValidationErrors | null {
  return parseAmount(control.value) > 0 ? null : { positive: true };
}

@Component({
  selector: 'app-investment-form',
  standalone: true,
  imports: [
    RouterLink, ReactiveFormsModule,
    MatFormFieldModule, MatInputModule, MatSelectModule, MatButtonModule,
    MatButtonToggleModule, MatDatepickerModule,
    MatProgressSpinnerModule, MatSnackBarModule, NgxMaskDirective,
    DatePipe, CurrencyBrlPipe,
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

        <mat-form-field appearance="outline" class="full-width">
          <mat-label>Categoria</mat-label>
          <mat-select formControlName="category">
            <mat-option [value]="null">Nenhuma</mat-option>
            @for (cat of topCategories(); track cat.id) {
              <mat-option [value]="cat.id">{{ cat.name }}</mat-option>
            }
          </mat-select>
        </mat-form-field>

        @if (subcategories().length > 0) {
          <mat-form-field appearance="outline" class="full-width">
            <mat-label>Subcategoria</mat-label>
            <mat-select formControlName="subcategory">
              @for (sub of subcategories(); track sub.id) {
                <mat-option [value]="sub.id">{{ sub.name }}</mat-option>
              }
            </mat-select>
            @if (form.get('subcategory')?.hasError('required')) {
              <mat-error>Selecione a subcategoria</mat-error>
            }
          </mat-form-field>
        }

        @if (cryptoCode(); as code) {
          <mat-form-field appearance="outline" class="full-width quantity-field" subscriptSizing="dynamic">
            <mat-label>Quantidade ({{ code }})</mat-label>
            <input matInput formControlName="quantity" inputmode="decimal"
              mask="separator.8" thousandSeparator="." decimalMarker="," />
            <mat-hint>
              @if (quote(); as q) {
                1 {{ code }} = {{ q.price | currencyBrl }} (CoinMarketCap, {{ q.fetched_at | date: 'HH:mm:ss' }}).
                O valor em R$ pode ser ajustado.
              } @else if (quoteUnavailable()) {
                Cotação indisponível agora — informe o valor em R$ manualmente.
              } @else {
                Ao alterar a quantidade, o valor em R$ é calculado pela cotação do momento.
              }
            </mat-hint>
            @if (form.get('quantity')?.invalid) {
              <mat-error>Informe a quantidade de {{ code }}</mat-error>
            }
          </mat-form-field>
        }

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
    .quantity-field { margin-bottom: 16px; }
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
  private readonly destroyRef = inject(DestroyRef);

  readonly kinds: InvestmentKind[] = ['aporte', 'resgate'];
  readonly kindLabels = INVESTMENT_KIND_LABELS;

  categories = signal<InvestmentCategory[]>([]);
  topCategories = computed(() => this.categories().filter((cat) => !cat.parent));
  /** Subcategorias da categoria selecionada. */
  subcategories = signal<InvestmentCategory[]>([]);
  /** Código da criptomoeda selecionada ('' quando não é cripto). */
  cryptoCode = signal('');
  /** Cotação usada no último cálculo do valor em R$. */
  quote = signal<CryptoQuote | null>(null);
  quoteUnavailable = signal(false);
  /** Moeda + quantidade do último cálculo: o valor em R$ só é refeito quando mudam. */
  private quoteKey = '';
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
    subcategory: [null],
    quantity: [''],
    notes: [''],
  });

  ngOnInit(): void {
    const { category, subcategory, quantity } = this.form.controls;

    category.valueChanges.pipe(takeUntilDestroyed(this.destroyRef)).subscribe(() => {
      subcategory.setValue(null, { emitEvent: false });
      this.syncCategoryState();
    });
    subcategory.valueChanges.pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.syncCategoryState());

    // Quantidade ou moeda alterada → valor em R$ pela cotação do momento.
    merge(category.valueChanges, subcategory.valueChanges, quantity.valueChanges).pipe(
      debounceTime(300),
      switchMap(() => this.fetchQuote()),
      takeUntilDestroyed(this.destroyRef),
    ).subscribe((cryptoQuote) => this.applyQuote(cryptoQuote));

    const id = this.route.snapshot.paramMap.get('id');
    const investment$: Observable<Investment | null> = id ? this.investmentService.get(id) : of(null);

    forkJoin([this.investmentService.listCategories(), investment$]).subscribe({
      next: ([categories, investment]) => {
        this.categories.set(categories);
        if (investment) {
          this.isEditing.set(true);
          this.investmentId = investment.id;
          this.patchInvestment(investment);
        }
        this.loadingData.set(false);
      },
      error: () => {
        this.snackBar.open(
          id ? 'Investimento não encontrado' : 'Erro ao carregar as categorias', 'OK', { duration: 3000 },
        );
        this.router.navigate(['/investments']);
      },
    });
  }

  /** Preenche o formulário sem recalcular o valor em R$ já gravado. */
  private patchInvestment(investment: Investment): void {
    const category = this.categories().find((cat) => cat.id === investment.category);
    this.form.patchValue({
      kind: investment.kind,
      description: investment.description,
      amount: investment.amount,
      date: new Date(investment.date + 'T00:00:00'),
      category: category?.parent ?? investment.category,
      subcategory: category?.parent ? category.id : null,
      quantity: investment.quantity ?? '',
      notes: investment.notes,
    }, { emitEvent: false });
    this.syncCategoryState();
    this.quoteKey = this.currentQuoteKey();
  }

  private currentQuoteKey(): string {
    const code = this.cryptoCode();
    const quantity = parseAmount(this.form.value.quantity);
    return code && quantity > 0 ? `${code}|${quantity}` : '';
  }

  /** Categoria que vai no lançamento: a subcategoria, quando houver. */
  private selectedCategory(): InvestmentCategory | undefined {
    const { category, subcategory } = this.form.value;
    return this.categories().find((cat) => cat.id === (subcategory || category));
  }

  /** Ajusta subcategorias, campo de quantidade e validações à categoria escolhida. */
  private syncCategoryState(): void {
    const { category, subcategory, quantity } = this.form.controls;

    const children = this.categories().filter((cat) => cat.parent && cat.parent === category.value);
    this.subcategories.set(children);
    subcategory.setValidators(children.length > 0 ? Validators.required : null);
    subcategory.updateValueAndValidity({ emitEvent: false });

    const code = this.selectedCategory()?.crypto_code ?? '';
    if (code !== this.cryptoCode()) {
      this.quote.set(null);
      this.quoteUnavailable.set(false);
    }
    this.cryptoCode.set(code);
    if (!code) quantity.setValue('', { emitEvent: false });
    quantity.setValidators(code ? [Validators.required, positiveQuantity] : null);
    quantity.updateValueAndValidity({ emitEvent: false });
  }

  /** Busca a cotação quando a moeda ou a quantidade mudaram desde o último cálculo. */
  private fetchQuote(): Observable<CryptoQuote | null> {
    const key = this.currentQuoteKey();
    if (key === this.quoteKey) return EMPTY;
    this.quoteKey = key;
    if (!key) return EMPTY;

    const code = this.cryptoCode();
    return this.investmentService.cryptoQuotes().pipe(
      map((quotes) => quotes.find((q) => q.code === code) ?? null),
      catchError(() => of(null)),
    );
  }

  private applyQuote(cryptoQuote: CryptoQuote | null): void {
    this.quote.set(cryptoQuote);
    this.quoteUnavailable.set(!cryptoQuote);
    if (!cryptoQuote) return;

    const value = parseAmount(this.form.value.quantity) * parseFloat(cryptoQuote.price);
    this.form.controls['amount'].setValue(Math.round(value * 100) / 100);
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
      category: val.subcategory || val.category || null,
      quantity: this.cryptoCode() ? parseAmount(val.quantity).toFixed(8) : null,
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
        const errors = err?.error;
        const message = errors?.amount?.[0] || errors?.quantity?.[0] || errors?.category?.[0]
          || errors?.detail || 'Erro ao salvar investimento.';
        this.snackBar.open(message, 'OK', { duration: 5000 });
      },
    });
  }
}
