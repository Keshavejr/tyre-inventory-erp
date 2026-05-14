from django.urls import path
from . import views

urlpatterns = [
    path('', views.dashboard, name='dashboard'),
    path('inventory/', views.inventory_list, name='inventory_list'),
    path('customers/', views.customers, name='customers'),
    path('reports/', views.reports, name='reports'),
    path('add/', views.add_tyre, name='add_tyre'),
    path('edit/<int:tyre_id>/', views.edit_tyre, name='edit_tyre'),
    path('delete/<int:tyre_id>/', views.delete_tyre, name='delete_tyre'),
    path('load-section/<str:section>/', views.load_section, name='load_section'),
path('tyre/<int:pk>/adjust/', views.adjust_stock, name='adjust_stock'),

#customer management
    path('customers/add/', views.add_customer, name='add_customer'),
    path('customers/edit/<int:pk>/', views.edit_customer, name='edit_customer'),
    path('customers/delete/<int:pk>/', views.delete_customer, name='delete_customer'),

#supplier management

    path('suppliers/', views.supplier_list, name='supplier_list'),
    path('suppliers/add/', views.add_supplier, name='add_supplier'),
path('suppliers/edit/<int:pk>/', views.edit_supplier, name='edit_supplier'),
path('suppliers/delete/<int:pk>/', views.delete_supplier, name='delete_supplier'),

#purchase management
    path('purchases/', views.purchase_list, name='purchase_list'),
    path('purchases/add/', views.add_purchase, name='add_purchase'),
    path('purchases/<int:pk>/receive/', views.receive_purchase, name='receive_purchase'),
path('purchases/<int:pk>/cancel/', views.cancel_purchase, name='cancel_purchase'),
path('mark-paid/<int:pk>/', views.mark_paid, name='mark_paid'),
 #invoice
    path('invoices/create/', views.create_invoice, name='create_invoice'),
    path('invoices/edit/<int:pk>/', views.edit_invoice, name='edit_invoice'),
    path('invoices/<int:pk>/', views.invoice_detail, name='invoice_detail'),
    path('invoices/', views.invoice_list, name='invoice_list'),
    path("invoice/<int:pk>/add-payment/", views.add_payment, name="add_payment"),
path('invoices/<int:pk>/add-item/', views.add_invoice_item, name='add_invoice_item'),
    path('invoices/<int:pk>/mark-sent/', views.mark_as_delivered, name='mark_as_delivered'),
    path('invoices/<int:pk>/mark-paid/', views.mark_as_paid, name='mark_as_paid'),
    path('invoices/<int:pk>/cancel/', views.cancel_invoice, name='cancel_invoice'),
#report
path('reports/sales/', views.sales_report, name='sales_report'),
path('reports/customers/', views.customer_report, name='customer_report'),
path('reports/products/', views.top_products_report, name='top_products_report'),

    path("invoices/<int:invoice_id>/sign/", views.mark_invoice_signed, name="mark_invoice_signed"),
path("invoices/<int:invoice_id>/submit/", views.mark_invoice_submitted, name="mark_invoice_submitted"),
path('api/predict/', views.predict, name="predict"),
path('customer/<int:pk>/', views.customer_detail, name='customer_detail'),
path('vehicle/delete/<int:pk>/', views.delete_vehicle, name='delete_vehicle'),
path('ajax/load-vehicles/', views.load_vehicles, name='ajax_load_vehicles'),
path('stock-history/<int:pk>/', views.stock_history, name='stock_history'),
path( 'invoices/<int:pk>/payment/',views.record_payment,name='record_payment'),
path('invoices/<int:pk>/toggle-gst/',views.toggle_gst,name='toggle_gst'),
]
