from django.contrib import admin
from import_export.admin import ImportExportModelAdmin
from import_export import resources
from auditlog.models import LogEntry
from mptt.admin import DraggableMPTTAdmin

from .models import (
    Category, Supplier, Warehouse, Product,
    ProductSupplier, ProductVariant, StockMovement
)


# ── Import/Export Resources ────────────────────────────────────────────────────

class ProductResource(resources.ModelResource):
    class Meta:
        model = Product
        fields = ('id', 'name', 'description', 'category__name', 'base_price', 'is_active')
        export_order = ('id', 'name', 'category__name', 'base_price', 'is_active')


class ProductVariantResource(resources.ModelResource):
    class Meta:
        model = ProductVariant
        fields = ('id', 'product__name', 'sku', 'barcode', 'price',
                  'current_stock', 'low_stock_threshold', 'is_active')


class SupplierResource(resources.ModelResource):
    class Meta:
        model = Supplier
        exclude = ('id',)


# ── Admin Classes ──────────────────────────────────────────────────────────────

@admin.register(Category)
class CategoryAdmin(DraggableMPTTAdmin):
    list_display = ('tree_actions', 'indented_title', 'slug')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ['name']


@admin.register(Supplier)
class SupplierAdmin(ImportExportModelAdmin):
    resource_class = SupplierResource
    list_display = ('name', 'email', 'phone', 'lead_time_days', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'email')


@admin.register(Warehouse)
class WarehouseAdmin(admin.ModelAdmin):
    list_display = ('name', 'location', 'manager', 'is_active')
    list_filter = ('is_active',)
    search_fields = ('name', 'location')


class ProductSupplierInline(admin.TabularInline):
    model = ProductSupplier
    extra = 1
    fields = ('supplier', 'supplier_sku', 'purchase_price', 'moq', 'is_preferred')


class ProductVariantInline(admin.TabularInline):
    model = ProductVariant
    extra = 0
    fields = ('sku', 'barcode', 'attributes', 'price', 'current_stock',
              'low_stock_threshold', 'is_active')
    readonly_fields = ('current_stock',)


@admin.register(Product)
class ProductAdmin(ImportExportModelAdmin):
    resource_class = ProductResource
    list_display = ('name', 'category', 'base_price', 'total_stock', 'is_active', 'created_at')
    list_filter = ('is_active', 'category')
    search_fields = ('name', 'description')
    inlines = [ProductSupplierInline, ProductVariantInline]
    readonly_fields = ('search_vector',)

    def total_stock(self, obj):
        return obj.total_stock
    total_stock.short_description = 'Stock'


@admin.register(ProductVariant)
class ProductVariantAdmin(ImportExportModelAdmin):
    resource_class = ProductVariantResource
    list_display = ('sku', 'product', 'price', 'current_stock',
                    'low_stock_threshold', 'is_low_stock_badge', 'is_active')
    list_filter = ('is_active', 'product__category')
    search_fields = ('sku', 'barcode', 'product__name')
    readonly_fields = ('current_stock',)

    def is_low_stock_badge(self, obj):
        from django.utils.html import format_html
        if obj.is_out_of_stock:
            return format_html('<span style="color:red;font-weight:bold">OUT</span>')
        if obj.is_low_stock:
            return format_html('<span style="color:orange;font-weight:bold">LOW</span>')
        return format_html('<span style="color:green">OK</span>')
    is_low_stock_badge.short_description = 'Status'


@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = ('created_at', 'variant', 'warehouse', 'transaction_type',
                    'quantity', 'reference', 'created_by')
    list_filter = ('transaction_type', 'warehouse')
    search_fields = ('variant__sku', 'reference', 'notes')
    readonly_fields = ('variant', 'warehouse', 'transaction_type', 'quantity',
                       'unit_cost', 'reference', 'notes', 'created_by', 'created_at')
    date_hierarchy = 'created_at'

    def has_add_permission(self, request):
        return False  # Movements only via service layer

    def has_change_permission(self, request, obj=None):
        return False  # Immutable ledger

    def has_delete_permission(self, request, obj=None):
        return False  # Immutable ledger


# Admin site branding
admin.site.site_header = "Inventory Management System"
admin.site.site_title = "IMS Admin"
admin.site.index_title = "Administration"
