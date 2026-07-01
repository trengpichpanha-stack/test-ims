"""
Service Layer — all inventory business logic lives here.
Views and API endpoints call these functions; they never touch ORM directly.

Key patterns implemented:
  - select_for_update(nowait=True) for pessimistic row-level locking
  - transaction.atomic() for ACID guarantees
  - transaction.on_commit() for post-commit side-effects (emails, Celery tasks)
  - Exponential backoff retry on lock contention
"""

import logging
import time
import random
from decimal import Decimal

from django.db import transaction, OperationalError
from django.db.models import F, Sum, Q
from django.contrib.postgres.search import SearchVector, SearchQuery, SearchRank
from django.utils import timezone

from .models import Product, ProductVariant, StockMovement, Warehouse, Supplier, ProductSupplier

logger = logging.getLogger(__name__)

# ─────────────────────────────────────────────────────────────────────────────
# STOCK OPERATIONS
# ─────────────────────────────────────────────────────────────────────────────

def execute_stock_in(
    variant_id: int,
    warehouse_id: int,
    quantity: int,
    unit_cost: Decimal = None,
    reference: str = '',
    notes: str = '',
    created_by=None,
) -> StockMovement:
    """Receive goods into a warehouse. Thread-safe via pessimistic lock."""
    if quantity <= 0:
        raise ValueError(f"Stock-in quantity must be positive, got {quantity}.")
    return _record_movement(
        variant_id=variant_id,
        warehouse_id=warehouse_id,
        quantity=quantity,
        transaction_type=StockMovement.TransactionType.IN,
        unit_cost=unit_cost,
        reference=reference,
        notes=notes,
        created_by=created_by,
    )


def execute_stock_out(
    variant_id: int,
    warehouse_id: int,
    quantity: int,
    reference: str = '',
    notes: str = '',
    created_by=None,
    max_retries: int = 3,
) -> StockMovement:
    """
    Dispatch goods from a warehouse.
    Implements select_for_update(nowait=True) + exponential backoff retry.
    """
    if quantity <= 0:
        raise ValueError(f"Stock-out quantity must be positive, got {quantity}.")

    for attempt in range(max_retries):
        try:
            return _record_movement(
                variant_id=variant_id,
                warehouse_id=warehouse_id,
                quantity=-quantity,  # negative delta for outgoing
                transaction_type=StockMovement.TransactionType.OUT,
                reference=reference,
                notes=notes,
                created_by=created_by,
                check_sufficiency=True,
            )
        except OperationalError:
            if attempt == max_retries - 1:
                raise
            # Exponential backoff with jitter to resolve lock contention
            sleep_time = (2 ** attempt) * 0.1 + random.uniform(0, 0.05)
            logger.warning(f"Lock contention on variant {variant_id}, retry {attempt + 1} in {sleep_time:.2f}s")
            time.sleep(sleep_time)


def execute_adjustment(
    variant_id: int,
    warehouse_id: int,
    new_quantity: int,
    reference: str = '',
    notes: str = '',
    created_by=None,
) -> StockMovement:
    """Adjust stock to an absolute target quantity (e.g., after a stocktake)."""
    with transaction.atomic():
        variant = ProductVariant.objects.select_for_update(nowait=True).get(id=variant_id)
        delta = new_quantity - variant.current_stock
        if delta == 0:
            raise ValueError("No adjustment needed; stock already at target.")

        movement = StockMovement.objects.create(
            variant=variant,
            warehouse_id=warehouse_id,
            transaction_type=StockMovement.TransactionType.ADJUSTMENT,
            quantity=delta,
            reference=reference,
            notes=notes,
            created_by=created_by,
        )
        # Atomically update denormalized cache
        ProductVariant.objects.filter(id=variant_id).update(
            current_stock=F('current_stock') + delta
        )
        transaction.on_commit(lambda: _trigger_post_movement(variant_id, delta))
        return movement


def execute_transfer(
    variant_id: int,
    from_warehouse_id: int,
    to_warehouse_id: int,
    quantity: int,
    reference: str = '',
    created_by=None,
) -> tuple[StockMovement, StockMovement]:
    """Transfer stock between warehouses atomically (two ledger rows)."""
    if quantity <= 0:
        raise ValueError("Transfer quantity must be positive.")

    with transaction.atomic():
        variant = ProductVariant.objects.select_for_update(nowait=True).get(id=variant_id)
        if variant.current_stock < quantity:
            raise ValueError(
                f"Insufficient stock: available {variant.current_stock}, requested {quantity}."
            )

        out_movement = StockMovement.objects.create(
            variant=variant,
            warehouse_id=from_warehouse_id,
            transaction_type=StockMovement.TransactionType.TRANSFER,
            quantity=-quantity,
            reference=reference,
            notes=f"Transfer to warehouse #{to_warehouse_id}",
            created_by=created_by,
        )
        in_movement = StockMovement.objects.create(
            variant=variant,
            warehouse_id=to_warehouse_id,
            transaction_type=StockMovement.TransactionType.TRANSFER,
            quantity=quantity,
            reference=reference,
            notes=f"Transfer from warehouse #{from_warehouse_id}",
            created_by=created_by,
        )
        ProductVariant.objects.filter(id=variant_id).update(
            current_stock=F('current_stock') - quantity
        )
        return out_movement, in_movement


# ─────────────────────────────────────────────────────────────────────────────
# INTERNAL HELPERS
# ─────────────────────────────────────────────────────────────────────────────

def _record_movement(
    variant_id, warehouse_id, quantity, transaction_type,
    unit_cost=None, reference='', notes='', created_by=None,
    check_sufficiency=False,
) -> StockMovement:
    """
    Core atomic movement recorder with pessimistic locking.
    Uses select_for_update(nowait=True) — raises OperationalError on contention.
    """
    with transaction.atomic():
        variant = ProductVariant.objects.select_for_update(nowait=True).get(id=variant_id)

        if check_sufficiency:
            required = abs(quantity)
            if variant.current_stock < required:
                raise ValueError(
                    f"Insufficient stock for SKU '{variant.sku}': "
                    f"available {variant.current_stock}, requested {required}."
                )

        movement = StockMovement.objects.create(
            variant=variant,
            warehouse_id=warehouse_id,
            transaction_type=transaction_type,
            quantity=quantity,
            unit_cost=unit_cost,
            reference=reference,
            notes=notes,
            created_by=created_by,
        )
        # Atomically update denormalized stock cache using F() to avoid read-modify-write
        ProductVariant.objects.filter(id=variant_id).update(
            current_stock=F('current_stock') + quantity
        )
        # Post-commit: trigger alerts AFTER lock is released
        transaction.on_commit(lambda: _trigger_post_movement(variant_id, quantity))
        return movement


def _trigger_post_movement(variant_id: int, quantity_delta: int):
    """
    Called after commit — safe to dispatch Celery tasks here.
    Low-stock alert fires if stock has dipped below threshold.
    """
    from .tasks import send_low_stock_alert  # avoid circular import
    try:
        variant = ProductVariant.objects.get(id=variant_id)
        if quantity_delta < 0 and variant.is_low_stock:
            send_low_stock_alert.apply_async(
                args=[variant_id],
                queue='notifications'
            )
    except ProductVariant.DoesNotExist:
        pass


# ─────────────────────────────────────────────────────────────────────────────
# FULL-TEXT SEARCH  (PostgreSQL FTS with GIN index)
# ─────────────────────────────────────────────────────────────────────────────

def search_products(query_string: str, category_id: int = None):
    """
    PostgreSQL Full-Text Search with weighted ranking.
    Title match weight 'A', description match weight 'C'.
    Falls back to trigram similarity for short queries.
    """
    if not query_string or not query_string.strip():
        qs = Product.objects.filter(is_active=True).select_related('category')
        if category_id:
            qs = qs.filter(category__id=category_id)
        return qs

    search_query = SearchQuery(query_string, search_type='websearch')

    # Use pre-computed search_vector field (GIN-indexed) if populated
    qs = Product.objects.filter(
        is_active=True,
        search_vector=search_query
    ).annotate(
        rank=SearchRank(F('search_vector'), search_query)
    ).select_related('category').order_by('-rank')

    # If no FTS results, fall back to icontains for partial matches
    if not qs.exists():
        qs = Product.objects.filter(
            is_active=True
        ).filter(
            Q(name__icontains=query_string) |
            Q(description__icontains=query_string) |
            Q(variants__sku__icontains=query_string)
        ).select_related('category').distinct()

    if category_id:
        qs = qs.filter(category__id=category_id)

    return qs


def rebuild_search_vectors():
    """
    Rebuilds pre-computed FTS vectors for all products.
    Run via management command or periodic Celery task.
    """
    vector = (
        SearchVector('name', weight='A') +
        SearchVector('description', weight='C')
    )
    Product.objects.update(search_vector=vector)
    logger.info("Rebuilt FTS search vectors for all products.")


# ─────────────────────────────────────────────────────────────────────────────
# INVENTORY ANALYTICS
# ─────────────────────────────────────────────────────────────────────────────

def get_stock_summary(warehouse_id: int = None):
    """Returns stock summary grouped by product variant."""
    qs = ProductVariant.objects.filter(is_active=True).select_related('product', 'product__category')
    if warehouse_id:
        warehouse_stock = (
            StockMovement.objects
            .filter(warehouse_id=warehouse_id)
            .values('variant_id')
            .annotate(qty=Sum('quantity'))
        )
        variant_ids = [r['variant_id'] for r in warehouse_stock if r['qty'] > 0]
        qs = qs.filter(id__in=variant_ids)
    return qs


def get_low_stock_variants(threshold: int = None):
    """Returns all variants below their individual low_stock_threshold."""
    qs = ProductVariant.objects.filter(is_active=True)
    if threshold:
        qs = qs.filter(current_stock__lte=threshold)
    else:
        qs = qs.filter(current_stock__lte=F('low_stock_threshold'))
    return qs.select_related('product', 'product__category').order_by('current_stock')


def get_inventory_value():
    """Total inventory value = SUM(current_stock * price) across all active variants."""
    result = ProductVariant.objects.filter(
        is_active=True, current_stock__gt=0
    ).aggregate(
        total_value=Sum(F('current_stock') * F('price'))
    )
    return result['total_value'] or Decimal('0.00')


def get_movement_history(variant_id: int = None, warehouse_id: int = None, days: int = 30):
    """Retrieves stock movement history filtered by variant/warehouse/period."""
    from datetime import timedelta
    cutoff = timezone.now() - timedelta(days=days)
    qs = StockMovement.objects.filter(created_at__gte=cutoff)
    if variant_id:
        qs = qs.filter(variant_id=variant_id)
    if warehouse_id:
        qs = qs.filter(warehouse_id=warehouse_id)
    return qs.select_related('variant__product', 'warehouse', 'created_by').order_by('-created_at')


def get_supplier_reorder_list():
    """
    Returns variants that need reordering, paired with their preferred supplier.
    """
    low_stock = get_low_stock_variants()
    reorder_items = []
    for variant in low_stock:
        preferred = ProductSupplier.objects.filter(
            product=variant.product, is_preferred=True
        ).select_related('supplier').first()
        if not preferred:
            preferred = ProductSupplier.objects.filter(
                product=variant.product
            ).select_related('supplier').first()
        reorder_items.append({
            'variant': variant,
            'supplier': preferred.supplier if preferred else None,
            'moq': preferred.moq if preferred else 1,
            'purchase_price': preferred.purchase_price if preferred else None,
            'suggested_qty': max(
                (preferred.moq if preferred else 1),
                variant.low_stock_threshold * 2 - variant.current_stock
            )
        })
    return reorder_items
