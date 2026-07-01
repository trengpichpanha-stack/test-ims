from rest_framework import serializers
from .models import (
    Category, Supplier, Warehouse, Product,
    ProductSupplier, ProductVariant, StockMovement
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'parent', 'description']


class SupplierSerializer(serializers.ModelSerializer):
    class Meta:
        model = Supplier
        fields = '__all__'


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Warehouse
        fields = '__all__'


class ProductSupplierSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source='supplier.name', read_only=True)

    class Meta:
        model = ProductSupplier
        fields = ['id', 'supplier', 'supplier_name', 'supplier_sku',
                  'purchase_price', 'moq', 'is_preferred']


class ProductVariantSerializer(serializers.ModelSerializer):
    is_low_stock = serializers.BooleanField(read_only=True)
    is_out_of_stock = serializers.BooleanField(read_only=True)
    attributes_display = serializers.CharField(read_only=True)

    class Meta:
        model = ProductVariant
        fields = ['id', 'product', 'sku', 'barcode', 'attributes',
                  'attributes_display', 'price', 'weight_kg', 'current_stock',
                  'low_stock_threshold', 'is_low_stock', 'is_out_of_stock', 'is_active']


class ProductListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    total_stock = serializers.IntegerField(read_only=True)
    variant_count = serializers.IntegerField(source='variants.count', read_only=True)

    class Meta:
        model = Product
        fields = ['id', 'name', 'category', 'category_name', 'base_price',
                  'total_stock', 'variant_count', 'is_active', 'created_at']


class ProductDetailSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    variants = ProductVariantSerializer(many=True, read_only=True)
    suppliers = ProductSupplierSerializer(source='productsupplier_set', many=True, read_only=True)
    total_stock = serializers.IntegerField(read_only=True)

    class Meta:
        model = Product
        fields = '__all__'


class StockMovementSerializer(serializers.ModelSerializer):
    variant_sku = serializers.CharField(source='variant.sku', read_only=True)
    product_name = serializers.CharField(source='variant.product.name', read_only=True)
    warehouse_name = serializers.CharField(source='warehouse.name', read_only=True)
    created_by_username = serializers.CharField(source='created_by.username', read_only=True)

    class Meta:
        model = StockMovement
        fields = ['id', 'variant', 'variant_sku', 'product_name', 'warehouse',
                  'warehouse_name', 'transaction_type', 'quantity', 'unit_cost',
                  'reference', 'notes', 'created_by', 'created_by_username', 'created_at']
        read_only_fields = ['created_at']


class StockInSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    unit_cost = serializers.DecimalField(max_digits=12, decimal_places=2, required=False)
    reference = serializers.CharField(max_length=200, required=False, default='')
    notes = serializers.CharField(required=False, default='')


class StockOutSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    reference = serializers.CharField(max_length=200, required=False, default='')
    notes = serializers.CharField(required=False, default='')


class StockAdjustmentSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    warehouse_id = serializers.IntegerField()
    new_quantity = serializers.IntegerField(min_value=0)
    reference = serializers.CharField(max_length=200, required=False, default='')
    notes = serializers.CharField(required=False, default='')


class StockTransferSerializer(serializers.Serializer):
    variant_id = serializers.IntegerField()
    from_warehouse_id = serializers.IntegerField()
    to_warehouse_id = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=1)
    reference = serializers.CharField(max_length=200, required=False, default='')
