from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    # Products
    path('products/', views.product_list, name='product_list'),
    path('products/<int:pk>/', views.product_detail, name='product_detail'),
    # Stock operations
    path('stock/in/', views.stock_in, name='stock_in'),
    path('stock/out/', views.stock_out, name='stock_out'),
    path('stock/adjustment/', views.stock_adjustment, name='stock_adjustment'),
    path('movements/', views.movement_list, name='movement_list'),
    # Suppliers & Warehouses
    path('suppliers/', views.supplier_list, name='supplier_list'),
    path('warehouses/', views.warehouse_list, name='warehouse_list'),
    # AJAX
    path('ajax/variant/<int:pk>/stock/', views.variant_stock_ajax, name='variant_stock_ajax'),
]

# Auth
from . import auth_views
urlpatterns += [
    path('accounts/register/', auth_views.register, name='register'),
]
