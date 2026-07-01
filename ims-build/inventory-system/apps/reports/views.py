from django.shortcuts import render
from django.contrib.auth.decorators import user_passes_test
from django.http import HttpResponse
from django.db.models import Sum, F, Q, Count
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone
from datetime import timedelta
import json

from apps.inventory.models import StockMovement, ProductVariant, Product, Warehouse
from apps.inventory import services

staff_required = user_passes_test(
    lambda u: u.is_active and (u.is_staff or u.is_superuser),
    login_url='/accounts/login/'
)


@staff_required
def reports_home(request):
    return render(request, 'reports/index.html')


@staff_required
def stock_summary_report(request):
    warehouse_id = request.GET.get('warehouse')
    variants = services.get_stock_summary(warehouse_id=warehouse_id or None)
    total_value = services.get_inventory_value()
    low_stock = services.get_low_stock_variants().count()
    out_of_stock = ProductVariant.objects.filter(is_active=True, current_stock__lte=0).count()
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'reports/stock_summary.html', {
        'variants': variants, 'total_value': total_value,
        'low_stock_count': low_stock, 'out_of_stock_count': out_of_stock,
        'warehouses': warehouses, 'selected_warehouse': warehouse_id,
    })


@staff_required
def movement_report(request):
    days = int(request.GET.get('days', 30))
    warehouse_id = request.GET.get('warehouse')
    tx_type = request.GET.get('type')
    movements = services.get_movement_history(warehouse_id=warehouse_id or None, days=days)
    if tx_type:
        movements = movements.filter(transaction_type=tx_type)
    daily = (
        movements.annotate(date=TruncDate('created_at'))
        .values('date', 'transaction_type')
        .annotate(total=Sum('quantity'))
        .order_by('date')
    )
    total_in  = movements.filter(quantity__gt=0).aggregate(s=Sum('quantity'))['s'] or 0
    total_out = movements.filter(quantity__lt=0).aggregate(s=Sum('quantity'))['s'] or 0
    warehouses = Warehouse.objects.filter(is_active=True)
    return render(request, 'reports/movement_report.html', {
        'movements': movements[:200],
        'daily_json': json.dumps([
            {'date': str(r['date']), 'type': r['transaction_type'], 'total': r['total']}
            for r in daily
        ]),
        'total_in': total_in, 'total_out': abs(total_out),
        'days': days, 'warehouses': warehouses,
        'tx_types': StockMovement.TransactionType.choices,
        'selected_type': tx_type,
    })


@staff_required
def low_stock_report(request):
    variants = services.get_low_stock_variants()
    reorder_items = services.get_supplier_reorder_list()
    return render(request, 'reports/low_stock.html', {
        'variants': variants, 'reorder_items': reorder_items,
    })


@staff_required
def inventory_value_report(request):
    by_category = (
        ProductVariant.objects.filter(is_active=True, current_stock__gt=0)
        .values('product__category__name')
        .annotate(
            total_value=Sum(F('current_stock') * F('price')),
            total_units=Sum('current_stock'),
            product_count=Count('product', distinct=True),
        ).order_by('-total_value')
    )
    top_products = (
        ProductVariant.objects.filter(is_active=True, current_stock__gt=0)
        .select_related('product', 'product__category')
        .annotate(value=F('current_stock') * F('price'))
        .order_by('-value')[:20]
    )
    total_value = services.get_inventory_value()
    return render(request, 'reports/inventory_value.html', {
        'by_category': by_category, 'top_products': top_products,
        'total_value': total_value,
        'category_json': json.dumps([
            {'category': r['product__category__name'] or 'Uncategorized',
             'value': float(r['total_value'] or 0)}
            for r in by_category
        ]),
    })


@staff_required
def export_movements_csv(request):
    import csv
    days = int(request.GET.get('days', 30))
    movements = services.get_movement_history(days=days)
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="movements_{days}days.csv"'
    writer = csv.writer(response)
    writer.writerow(['Date', 'SKU', 'Product', 'Warehouse', 'Type',
                     'Quantity', 'Unit Cost', 'Reference', 'Notes', 'Created By'])
    for m in movements:
        writer.writerow([
            m.created_at.strftime('%Y-%m-%d %H:%M'), m.variant.sku,
            m.variant.product.name, m.warehouse.name,
            m.get_transaction_type_display(), m.quantity,
            m.unit_cost or '', m.reference, m.notes,
            m.created_by.username if m.created_by else '',
        ])
    return response


@staff_required
def stock_summary_pdf(request):
    try:
        from weasyprint import HTML
        from django.template.loader import render_to_string
        variants = services.get_stock_summary()
        total_value = services.get_inventory_value()
        html_string = render_to_string('reports/pdf/stock_summary_pdf.html', {
            'variants': variants, 'total_value': total_value,
            'generated_at': timezone.now(),
        })
        pdf_file = HTML(string=html_string).write_pdf()
        response = HttpResponse(pdf_file, content_type='application/pdf')
        response['Content-Disposition'] = 'attachment; filename="stock_summary.pdf"'
        return response
    except ImportError:
        return HttpResponse("WeasyPrint not available.", status=503)
    except Exception as e:
        return HttpResponse(f"PDF error: {e}", status=500)
