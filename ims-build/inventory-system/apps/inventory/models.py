from django.db import models
from django.contrib.auth import get_user_model
from django.contrib.postgres.search import SearchVectorField
from django.contrib.postgres.indexes import GinIndex
from django.core.validators import MinValueValidator
from mptt.models import MPTTModel, TreeForeignKey

User = get_user_model()


# ─────────────────────────────────────────────
# CATEGORY  (Hierarchical via django-mptt)
# ─────────────────────────────────────────────
class Category(MPTTModel):
    """
    Self-referential tree using MPTT for O(1) subtree queries.
    Example path: Electronics > Computers > Laptops > Gaming Laptops
    """
    name = models.CharField(max_length=200)
    slug = models.SlugField(unique=True)
    parent = TreeForeignKey(
        'self', on_delete=models.CASCADE,
        null=True, blank=True, related_name='children'
    )
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class MPTTMeta:
        order_insertion_by = ['name']

    class Meta:
        verbose_name_plural = 'Categories'

    def __str__(self):
        return self.name


# ─────────────────────────────────────────────
# SUPPLIER
# ─────────────────────────────────────────────
class Supplier(models.Model):
    name = models.CharField(max_length=200)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=50, blank=True)
    address = models.TextField(blank=True)
    contact_person = models.CharField(max_length=200, blank=True)
    lead_time_days = models.PositiveIntegerField(
        default=7,
        help_text='Average days from order to delivery'
    )
    is_active = models.BooleanField(default=True)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


# ─────────────────────────────────────────────
# WAREHOUSE
# ─────────────────────────────────────────────
class Warehouse(models.Model):
    name = models.CharField(max_length=200)
    location = models.CharField(max_length=300)
    manager = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, blank=True,
        related_name='managed_warehouses'
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.location})"


# ─────────────────────────────────────────────
# PRODUCT
# ─────────────────────────────────────────────
class Product(models.Model):
    name = models.CharField(max_length=300)
    description = models.TextField(blank=True)
    category = TreeForeignKey(
        Category, on_delete=models.SET_NULL,
        null=True, blank=True, related_name='products'
    )
    suppliers = models.ManyToManyField(
        Supplier, through='ProductSupplier', related_name='products'
    )
    base_price = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    image = models.ImageField(upload_to='products/', null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # PostgreSQL Full-Text Search vector (GIN-indexed, pre-computed)
    search_vector = SearchVectorField(null=True, blank=True)

    class Meta:
        ordering = ['name']
        indexes = [
            GinIndex(fields=['search_vector'], name='product_fts_gin_idx'),
        ]

    def __str__(self):
        return self.name

    @property
    def total_stock(self):
        return sum(v.current_stock for v in self.variants.filter(is_active=True))


# ─────────────────────────────────────────────
# PRODUCT ↔ SUPPLIER intermediary (explicit join table)
# ─────────────────────────────────────────────
class ProductSupplier(models.Model):
    """
    Explicit many-to-many through table.
    Captures vendor-specific SKU, purchase price, and MOQ.
    """
    product = models.ForeignKey(Product, on_delete=models.CASCADE)
    supplier = models.ForeignKey(Supplier, on_delete=models.CASCADE)
    supplier_sku = models.CharField(max_length=100, blank=True, verbose_name='Supplier SKU')
    purchase_price = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    moq = models.PositiveIntegerField(default=1, verbose_name='Min. Order Qty')
    is_preferred = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('product', 'supplier')
        verbose_name = 'Product–Supplier Link'

    def __str__(self):
        return f"{self.supplier.name} → {self.product.name}"


# ─────────────────────────────────────────────
# PRODUCT VARIANT  (SKU-level tracking)
# ─────────────────────────────────────────────
class ProductVariant(models.Model):
    """
    Hybrid schema: fixed columns for universal fields, JSONField (jsonb)
    for arbitrary variant attributes (color, size, material, etc.).
    UniqueConstraint prevents duplicate SKU combinations.
    """
    product = models.ForeignKey(
        Product, on_delete=models.CASCADE, related_name='variants'
    )
    sku = models.CharField(max_length=100, unique=True, verbose_name='SKU')
    barcode = models.CharField(max_length=100, blank=True)
    # Arbitrary attributes stored as jsonb for flexibility without schema migrations
    attributes = models.JSONField(
        default=dict,
        help_text='e.g. {"color": "Red", "size": "XL", "material": "Cotton"}'
    )
    price = models.DecimalField(
        max_digits=12, decimal_places=2,
        validators=[MinValueValidator(0)]
    )
    weight_kg = models.DecimalField(max_digits=8, decimal_places=3, null=True, blank=True)
    # Denormalized current stock — kept in sync atomically with StockMovement ledger
    current_stock = models.IntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=10)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['sku']
        constraints = [
            models.UniqueConstraint(
                fields=['product', 'sku'],
                name='unique_product_variant_sku'
            )
        ]

    def __str__(self):
        return f"{self.product.name} | {self.sku}"

    @property
    def is_low_stock(self):
        return self.current_stock <= self.low_stock_threshold

    @property
    def is_out_of_stock(self):
        return self.current_stock <= 0

    def attributes_display(self):
        return ', '.join(f"{k}: {v}" for k, v in self.attributes.items())


# ─────────────────────────────────────────────
# STOCK MOVEMENT  (Immutable Ledger)
# ─────────────────────────────────────────────
class StockMovement(models.Model):
    """
    Event-sourced / immutable ledger pattern.
    Every stock change is a permanent row — never updated or deleted.
    current_stock on ProductVariant is the denormalized read-cache,
    updated atomically in the same transaction.
    """
    class TransactionType(models.TextChoices):
        IN = 'IN', 'Stock In (Purchase/Receive)'
        OUT = 'OUT', 'Stock Out (Sale/Dispatch)'
        ADJUSTMENT = 'ADJUSTMENT', 'Manual Adjustment'
        RETURN = 'RETURN', 'Customer Return'
        TRANSFER = 'TRANSFER', 'Warehouse Transfer'
        DAMAGE = 'DAMAGE', 'Damaged / Write-off'

    variant = models.ForeignKey(
        ProductVariant, on_delete=models.PROTECT, related_name='movements'
    )
    warehouse = models.ForeignKey(
        Warehouse, on_delete=models.PROTECT, related_name='movements'
    )
    transaction_type = models.CharField(
        max_length=20, choices=TransactionType.choices
    )
    # Positive = incoming, Negative = outgoing
    quantity = models.IntegerField(
        help_text='Positive for IN/RETURN, negative for OUT/DAMAGE/TRANSFER'
    )
    unit_cost = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    reference = models.CharField(
        max_length=200, blank=True,
        help_text='PO number, SO number, or adjustment reference'
    )
    notes = models.TextField(blank=True)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='stock_movements'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['variant', 'created_at']),
            models.Index(fields=['warehouse', 'transaction_type']),
        ]

    def __str__(self):
        sign = '+' if self.quantity > 0 else ''
        return f"[{self.transaction_type}] {self.variant.sku} {sign}{self.quantity} @ {self.warehouse.name}"

    def save(self, *args, **kwargs):
        # Ledger rows are immutable after creation
        if self.pk:
            raise ValueError("StockMovement records are immutable and cannot be modified.")
        super().save(*args, **kwargs)
