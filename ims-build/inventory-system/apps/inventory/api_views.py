from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import Category, Supplier, Warehouse, Product, ProductVariant, StockMovement
from .serializers import (
    CategorySerializer, SupplierSerializer, WarehouseSerializer,
    ProductListSerializer, ProductDetailSerializer, ProductVariantSerializer,
    StockMovementSerializer, StockInSerializer, StockOutSerializer,
    StockAdjustmentSerializer, StockTransferSerializer,
)
from . import services


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [SearchFilter]
    search_fields = ['name']


class SupplierViewSet(viewsets.ModelViewSet):
    queryset = Supplier.objects.filter(is_active=True)
    serializer_class = SupplierSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'email']
    ordering_fields = ['name', 'lead_time_days']


class WarehouseViewSet(viewsets.ModelViewSet):
    queryset = Warehouse.objects.filter(is_active=True)
    serializer_class = WarehouseSerializer
    permission_classes = [IsAuthenticated]


class ProductViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['category', 'is_active']
    ordering_fields = ['name', 'base_price', 'created_at']

    def get_queryset(self):
        qs = Product.objects.filter(is_active=True).select_related('category')
        q = self.request.query_params.get('q')
        category_id = self.request.query_params.get('category')
        if q:
            return services.search_products(q, category_id=category_id)
        return qs

    def get_serializer_class(self):
        if self.action == 'retrieve':
            return ProductDetailSerializer
        return ProductListSerializer

    @action(detail=False, methods=['get'])
    def low_stock(self, request):
        variants = services.get_low_stock_variants()
        serializer = ProductVariantSerializer(variants, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def reorder_list(self, request):
        items = services.get_supplier_reorder_list()
        data = [
            {
                'sku': i['variant'].sku,
                'product': i['variant'].product.name,
                'current_stock': i['variant'].current_stock,
                'threshold': i['variant'].low_stock_threshold,
                'supplier': i['supplier'].name if i['supplier'] else None,
                'moq': i['moq'],
                'suggested_qty': i['suggested_qty'],
                'purchase_price': str(i['purchase_price']) if i['purchase_price'] else None,
            }
            for i in items
        ]
        return Response(data)


class ProductVariantViewSet(viewsets.ModelViewSet):
    queryset = ProductVariant.objects.filter(is_active=True).select_related('product')
    serializer_class = ProductVariantSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter]
    filterset_fields = ['product', 'is_active']
    search_fields = ['sku', 'barcode']


class StockMovementViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = StockMovementSerializer
    permission_classes = [IsAuthenticated]
    filter_backends = [DjangoFilterBackend, OrderingFilter]
    filterset_fields = ['variant', 'warehouse', 'transaction_type']
    ordering_fields = ['created_at']

    def get_queryset(self):
        return services.get_movement_history(
            variant_id=self.request.query_params.get('variant'),
            warehouse_id=self.request.query_params.get('warehouse'),
            days=int(self.request.query_params.get('days', 30)),
        )

    @action(detail=False, methods=['post'])
    def stock_in(self, request):
        serializer = StockInSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            movement = services.execute_stock_in(**serializer.validated_data, created_by=request.user)
            return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)
        except (ValueError, Exception) as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def stock_out(self, request):
        serializer = StockOutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            movement = services.execute_stock_out(**serializer.validated_data, created_by=request.user)
            return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def adjustment(self, request):
        serializer = StockAdjustmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            movement = services.execute_adjustment(**serializer.validated_data, created_by=request.user)
            return Response(StockMovementSerializer(movement).data, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

    @action(detail=False, methods=['post'])
    def transfer(self, request):
        serializer = StockTransferSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            out_mv, in_mv = services.execute_transfer(**serializer.validated_data, created_by=request.user)
            return Response({
                'out_movement': StockMovementSerializer(out_mv).data,
                'in_movement': StockMovementSerializer(in_mv).data,
            }, status=status.HTTP_201_CREATED)
        except ValueError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
