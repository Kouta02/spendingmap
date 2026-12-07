import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatIconModule } from '@angular/material/icon';
import { MatTooltipModule } from '@angular/material/tooltip';
import { MatProgressSpinnerModule } from '@angular/material/progress-spinner';
import { MatRadioModule } from '@angular/material/radio';
import { FormsModule } from '@angular/forms';
import { MatDialog } from '@angular/material/dialog';

import { CategoryService } from '../../../../core/services/category.service';
import { Category } from '../../../../core/models';
import {
  ConfirmDialog,
  ConfirmDialogData,
} from '../../../../shared/components/confirm-dialog/confirm-dialog';
import {
  CATEGORY_MODES,
  CategoryMode,
  FlatCategory,
  injectFlatCategoryApis,
  parseCategoryMode,
} from '../../category-mode';

@Component({
  selector: 'app-category-list',
  standalone: true,
  imports: [
    RouterLink,
    FormsModule,
    MatButtonModule,
    MatIconModule,
    MatTooltipModule,
    MatProgressSpinnerModule,
    MatRadioModule,
  ],
  template: `
    <div class="page-header">
      <h1>Categorias</h1>
      <a mat-fab extended
        [routerLink]="['/settings/categories/new']"
        [queryParams]="{type: selectedType()}">
        <mat-icon>add</mat-icon>
        Nova Categoria
      </a>
    </div>

    <div class="type-toggle">
      <mat-radio-group [value]="selectedType()" (change)="onTypeChange($event.value)">
        @for (mode of modes; track mode.value) {
          <mat-radio-button [value]="mode.value">{{ mode.label }}</mat-radio-button>
        }
      </mat-radio-group>
    </div>

    @if (loading()) {
      <div class="loading">
        <mat-spinner diameter="40" />
      </div>
    } @else if (selectedType() === 'expense') {
      <!-- Categorias de despesa (árvore hierárquica) -->
      @if (expenseCategories().length === 0) {
        <div class="empty-state">
          <mat-icon>category</mat-icon>
          <p>Nenhuma categoria de despesa cadastrada.</p>
          <a mat-flat-button routerLink="/settings/categories/new" [queryParams]="{type: 'expense'}">Criar categoria</a>
        </div>
      } @else {
        <div class="tree">
          @for (cat of expenseCategories(); track cat.id) {
            <div class="tree-node depth-0">
              <div class="node-content">
                <span class="color-dot" [style.background-color]="cat.color || '#ccc'"></span>
                @if (cat.icon) {
                  <mat-icon class="cat-icon">{{ cat.icon }}</mat-icon>
                }
                <span class="cat-name">{{ cat.name }}</span>
                <span class="actions">
                  <a mat-icon-button [routerLink]="['/settings/categories', cat.id, 'edit']" [queryParams]="{type: 'expense'}" matTooltip="Editar" class="small-btn">
                    <mat-icon>edit</mat-icon>
                  </a>
                  <a mat-icon-button [routerLink]="['/settings/categories', 'new']" [queryParams]="{parent: cat.id, type: 'expense'}" matTooltip="Adicionar subcategoria" class="small-btn">
                    <mat-icon>add</mat-icon>
                  </a>
                  <button mat-icon-button (click)="confirmDeleteExpense(cat)" matTooltip="Excluir" color="warn" class="small-btn">
                    <mat-icon>delete</mat-icon>
                  </button>
                </span>
              </div>
            </div>
            @for (child of cat.children; track child.id) {
              <div class="tree-node depth-1">
                <div class="node-content">
                  <span class="color-dot" [style.background-color]="child.color || cat.color || '#ccc'"></span>
                  @if (child.icon) {
                    <mat-icon class="cat-icon">{{ child.icon }}</mat-icon>
                  }
                  <span class="cat-name">{{ child.name }}</span>
                  <span class="actions">
                    <a mat-icon-button [routerLink]="['/settings/categories', child.id, 'edit']" [queryParams]="{type: 'expense'}" matTooltip="Editar" class="small-btn">
                      <mat-icon>edit</mat-icon>
                    </a>
                    <a mat-icon-button [routerLink]="['/settings/categories', 'new']" [queryParams]="{parent: child.id, type: 'expense'}" matTooltip="Adicionar subcategoria" class="small-btn">
                      <mat-icon>add</mat-icon>
                    </a>
                    <button mat-icon-button (click)="confirmDeleteExpense(child)" matTooltip="Excluir" color="warn" class="small-btn">
                      <mat-icon>delete</mat-icon>
                    </button>
                  </span>
                </div>
              </div>
              @for (grandchild of child.children; track grandchild.id) {
                <div class="tree-node depth-2">
                  <div class="node-content">
                    <span class="color-dot" [style.background-color]="grandchild.color || child.color || cat.color || '#ccc'"></span>
                    @if (grandchild.icon) {
                      <mat-icon class="cat-icon">{{ grandchild.icon }}</mat-icon>
                    }
                    <span class="cat-name">{{ grandchild.name }}</span>
                    <span class="actions">
                      <a mat-icon-button [routerLink]="['/settings/categories', grandchild.id, 'edit']" [queryParams]="{type: 'expense'}" matTooltip="Editar" class="small-btn">
                        <mat-icon>edit</mat-icon>
                      </a>
                      <a mat-icon-button [routerLink]="['/settings/categories', 'new']" [queryParams]="{parent: grandchild.id, type: 'expense'}" matTooltip="Adicionar subcategoria" class="small-btn">
                        <mat-icon>add</mat-icon>
                      </a>
                      <button mat-icon-button (click)="confirmDeleteExpense(grandchild)" matTooltip="Excluir" color="warn" class="small-btn">
                        <mat-icon>delete</mat-icon>
                      </button>
                    </span>
                  </div>
                </div>
              }
            }
          }
        </div>
      }
    } @else {
      <!-- Categorias planas (receita ou investimento) -->
      @if (flatCategories().length === 0) {
        <div class="empty-state">
          <mat-icon>category</mat-icon>
          <p>Nenhuma categoria de {{ modeSingular() }} cadastrada.</p>
          <a mat-flat-button routerLink="/settings/categories/new" [queryParams]="{type: selectedType()}">Criar categoria</a>
        </div>
      } @else {
        <div class="tree">
          @for (cat of flatCategories(); track cat.id) {
            <div class="tree-node" [class.depth-0]="!cat.parent" [class.depth-1]="cat.parent">
              <div class="node-content">
                <span class="color-dot" [style.background-color]="cat.color || '#ccc'"></span>
                @if (cat.icon) {
                  <mat-icon class="cat-icon">{{ cat.icon }}</mat-icon>
                }
                <span class="cat-name">{{ cat.name }}</span>
                <span class="actions">
                  <a mat-icon-button [routerLink]="['/settings/categories', cat.id, 'edit']" [queryParams]="{type: selectedType()}" matTooltip="Editar" class="small-btn">
                    <mat-icon>edit</mat-icon>
                  </a>
                  <button mat-icon-button (click)="confirmDeleteFlat(cat)" matTooltip="Excluir" color="warn" class="small-btn">
                    <mat-icon>delete</mat-icon>
                  </button>
                </span>
              </div>
            </div>
          }
        </div>
      }
    }
  `,
  styles: `
    .page-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 24px;
    }
    .page-header h1 { margin: 0; font-size: 1.5rem; }
    .tree { max-width: 700px; }
    .tree-node {
      border-bottom: 1px solid var(--mat-sys-outline-variant);
    }
    .node-content {
      display: flex;
      align-items: center;
      gap: 8px;
      padding: 8px 0;
    }
    .depth-0 .node-content { padding-left: 0; }
    .depth-1 .node-content { padding-left: 32px; }
    .depth-2 .node-content { padding-left: 64px; }
    .color-dot {
      display: inline-block;
      width: 16px;
      height: 16px;
      border-radius: 50%;
      border: 1px solid rgba(0,0,0,0.12);
      flex-shrink: 0;
    }
    .cat-icon {
      font-size: 20px;
      width: 20px;
      height: 20px;
      color: var(--mat-sys-on-surface-variant);
    }
    .cat-name {
      flex: 1;
      font-size: 0.95rem;
    }
    .depth-0 .cat-name { font-weight: 500; }
    .actions {
      display: flex;
      gap: 0;
      opacity: 0.5;
      transition: opacity 0.15s;
    }
    .tree-node:hover .actions { opacity: 1; }
    .small-btn {
      transform: scale(0.85);
    }
    .loading {
      display: flex;
      justify-content: center;
      padding: 48px;
    }
    .empty-state {
      display: flex;
      flex-direction: column;
      align-items: center;
      padding: 48px;
      gap: 16px;
      color: var(--mat-sys-on-surface-variant);
    }
    .empty-state mat-icon {
      font-size: 48px;
      width: 48px;
      height: 48px;
    }
    .type-toggle {
      margin-bottom: 20px;
    }
    .type-toggle mat-radio-button {
      margin-right: 16px;
    }
  `,
})
export class CategoryList implements OnInit {
  private readonly categoryService = inject(CategoryService);
  private readonly flatApis = injectFlatCategoryApis();
  private readonly route = inject(ActivatedRoute);
  private readonly dialog = inject(MatDialog);

  readonly modes = CATEGORY_MODES;

  expenseCategories = signal<Category[]>([]);
  /** Categorias do modo plano selecionado (receita ou investimento). */
  flatCategories = signal<FlatCategory[]>([]);
  loading = signal(true);
  selectedType = signal<CategoryMode>('expense');
  modeSingular = computed(
    () => this.modes.find((mode) => mode.value === this.selectedType())!.singular,
  );

  ngOnInit(): void {
    // O formulário devolve `?type=` para a lista reabrir no mesmo conjunto.
    this.selectedType.set(parseCategoryMode(this.route.snapshot.queryParamMap.get('type')));
    this.loadCategories();
  }

  onTypeChange(type: CategoryMode): void {
    this.selectedType.set(type);
    this.loadCategories();
  }

  loadCategories(): void {
    this.loading.set(true);
    const mode = this.selectedType();
    if (mode === 'expense') {
      this.categoryService.tree().subscribe({
        next: (cats) => {
          this.expenseCategories.set(cats);
          this.loading.set(false);
        },
        error: () => this.loading.set(false),
      });
    } else {
      this.flatApis[mode].listCategories().subscribe({
        next: (cats) => {
          this.flatCategories.set(cats);
          this.loading.set(false);
        },
        error: () => this.loading.set(false),
      });
    }
  }

  confirmDeleteExpense(category: Category): void {
    const hasChildren = category.children && category.children.length > 0;
    const message = hasChildren
      ? `Deseja excluir "${category.name}" e todas as suas subcategorias?`
      : `Deseja excluir "${category.name}"?`;

    const ref = this.dialog.open(ConfirmDialog, {
      data: {
        title: 'Excluir Categoria',
        message,
        confirmText: 'Excluir',
      } as ConfirmDialogData,
    });

    ref.afterClosed().subscribe((confirmed) => {
      if (confirmed) {
        this.categoryService.delete(category.id).subscribe(() => {
          this.loadCategories();
        });
      }
    });
  }

  confirmDeleteFlat(category: FlatCategory): void {
    const mode = this.selectedType();
    if (mode === 'expense') return;

    const ref = this.dialog.open(ConfirmDialog, {
      data: {
        title: 'Excluir Categoria',
        message: this.flatCategories().some((cat) => cat.parent === category.id)
          ? `Deseja excluir "${category.name}" e todas as suas subcategorias?`
          : `Deseja excluir "${category.name}"?`,
        confirmText: 'Excluir',
      } as ConfirmDialogData,
    });

    ref.afterClosed().subscribe((confirmed) => {
      if (confirmed) {
        this.flatApis[mode].deleteCategory(category.id).subscribe(() => {
          this.loadCategories();
        });
      }
    });
  }
}
