from django.urls import path
from . import views

urlpatterns = [
    path('', views.reports_home, name='reports_home'),
    path('stock-summary/', views.stock_summary_report, name='stock_summary'),
    path('movements/', views.movement_report, name='movement_report'),
    path('low-stock/', views.low_stock_report, name='low_stock_report'),
    path('inventory-value/', views.inventory_value_report, name='inventory_value'),
    path('export/movements.csv', views.export_movements_csv, name='export_movements_csv'),
    path('pdf/stock-summary/', views.stock_summary_pdf, name='stock_summary_pdf'),
]
