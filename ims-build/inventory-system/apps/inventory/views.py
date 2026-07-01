from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Count, Q
from django.http import JsonResponse
from django.core.paginator import Paginator

from .models import Product, ProductVariant, StockMovement, Warehouse, Supplier, Category
from . import services


@login_required
def dashboard(request):
    total_products = Product.objects.filter(is_active=True).count()
    total_variants = ProductVariant.objects.filter(is_active=True).count()
    low_stock = services.get_low_stock_variants().count()
    out_of_stock = ProductVariant.objects.filter(is_active=True, current_stock__lte=0).count()
    inventory_value = services.get_inventory_value()
    recent_movements = services.get_movement_history(days=7)[:10]
    warehouses = Warehouse.objects.filter(is_active=True)
    top_low_stock = services.get_low_stock_variants()[:8]

    from django.utils import timezone
    from datetime import timedelta
    from django.db.models.functions import TruncDate
    trend_data = (
        StockMovement.objects
        .filter(created_at__gte=timezone.now() - timedelta(days=7))
        .annotate(date=TruncDate('created_at'))
        .values('date', 'transaction_type')
        .annotate(total=Sum('quantity'))
        .order_by('date')
    )
    context = {
        'total_products': total_products,
        'total_variants': total_variants,
        'low_stock_count': low_stock,
        'out_of_stock_count': out_of_stock,
        'inventory_value': inventory_value,
        'recent_movements': recent_movements,
        'warehouses': warehouses,
        'top_low_stock': top_low_stock,
        'trend_data': list(trend_data),
    }
    return render(request, 'dashboard/index.html', context)


@login_required
def product_list(request):
    query = request.GET.get('q', '')
    category_id = request.GET.get('category')
    if query:
        products = services.search_products(query, category_id=category_id or None)
    else:
        products = Product.objects.filter(is_active=True).select_related('category')
        if category_id:
            products = products.filter(category__id=category_id)
    paginator = Paginator(products, 20)
    page = paginator.get_page(request.GET.get('page'))
    categories = Category.objects.all()
    return render(request, 'inventory/product_list.html', {
        'page_obj': page, 'query': query,
        'categories': categories, 'selected_category': category_id,
    })


@login_required
def product_detail(request, pk):
    product = get_object_or_404(Product, pk=pk)
    variants = product.variants.filter(is_active=True)
    movements = StockMovement.objects.filter(
        variant__product=product
    ).select_related('warehouse', 'created_by').order_by('-created_at')[:20]
    suppliers = product.productsupplier_set.select_related('supplier')
    return render(request, 'inventory/product_detail.html', {
        'product': product, 'variants': variants,
        'movements': movements, 'suppliers': suppliers,
    })


@login_required
def stock_in(request):
    if request.method == 'POST':
        try:
            services.execute_stock_in(
                variant_id=int(request.POST['variant_id']),
                warehouse_id=int(request.POST['warehouse_id']),
                quantity=int(request.POST['quantity']),
                unit_cost=request.POST.get('unit_cost') or None,
                reference=request.POST.get('reference', ''),
                notes=request.POST.get('notes', ''),
                created_by=request.user,
            )
            messages.success(request, "Stock received successfully.")
            return redirect('movement_list')
        except (ValueError, Exception) as e:
            messages.error(request, str(e))
    variants = ProductVariant.objects.filter(is_active=True).select_related('product')
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'inventory/stock_in.html', {
        'variants': variants, 'warehouses': warehouses
    })


@login_required
def stock_out(request):
    if request.method == 'POST':
        try:
            services.execute_stock_out(
                variant_id=int(request.POST['variant_id']),
                warehouse_id=int(request.POST['warehouse_id']),
                quantity=int(request.POST['quantity']),
                reference=request.POST.get('reference', ''),
                notes=request.POST.get('notes', ''),
                created_by=request.user,
            )
            messages.success(request, "Stock dispatched successfully.")
            return redirect('movement_list')
        except (ValueError, Exception) as e:
            messages.error(request, str(e))
    variants = ProductVariant.objects.filter(is_active=True).select_related('product')
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'inventory/stock_out.html', {
        'variants': variants, 'warehouses': warehouses
    })


@login_required
def stock_adjustment(request):
    if request.method == 'POST':
        try:
            services.execute_adjustment(
                variant_id=int(request.POST['variant_id']),
                warehouse_id=int(request.POST['warehouse_id']),
                new_quantity=int(request.POST['new_quantity']),
                reference=request.POST.get('reference', ''),
                notes=request.POST.get('notes', ''),
                created_by=request.user,
            )
            messages.success(request, "Stock adjusted successfully.")
            return redirect('movement_list')
        except (ValueError, Exception) as e:
            messages.error(request, str(e))
    variants = ProductVariant.objects.filter(is_active=True).select_related('product')
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'inventory/stock_adjustment.html', {
        'variants': variants, 'warehouses': warehouses
    })


@login_required
def movement_list(request):
    movements = services.get_movement_history(
        variant_id=request.GET.get('variant') or None,
        warehouse_id=request.GET.get('warehouse') or None,
        days=int(request.GET.get('days', 30)),
    )
    paginator = Paginator(movements, 25)
    page = paginator.get_page(request.GET.get('page'))
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'inventory/movement_list.html', {
        'page_obj': page, 'warehouses': warehouses,
        'days': request.GET.get('days', 30),
    })


@login_required
def supplier_list(request):
    suppliers = Supplier.objects.filter(is_active=True).annotate(product_count=Count('products'))
    return render(request, 'inventory/supplier_list.html', {'suppliers': suppliers})


@login_required
def warehouse_list(request):
    warehouses = Warehouse.objects.filter(is_active=True).annotate(movement_count=Count('movements'))
    return render(request, 'inventory/warehouse_list.html', {'warehouses': warehouses})


@login_required
def variant_stock_ajax(request, pk):
    variant = get_object_or_404(ProductVariant, pk=pk)
    return JsonResponse({
        'current_stock': variant.current_stock,
        'is_low_stock': variant.is_low_stock,
        'is_out_of_stock': variant.is_out_of_stock,
        'threshold': variant.low_stock_threshold,
    })
