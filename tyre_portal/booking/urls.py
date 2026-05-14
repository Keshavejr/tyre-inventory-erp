from django.urls import path
from . import views

app_name = 'booking'

urlpatterns = [
    path('', views.home, name='home'),
    path('about/', views.about, name='about'),
    path('contact/', views.contact, name='contact'),
    path('services/', views.services, name='services'),
    path('book/', views.add_booking, name='add_booking'),
    path('availability/', views.check_availability, name='availability'),
    path("generate-invoice/<int:booking_id>/", views.generate_invoice_from_booking, name="generate_invoice_from_booking"),
    path('track/', views.track_booking, name='track_booking'),
    path('booking/confirm/<int:booking_id>/', views.confirm_booking_view, name='confirm_booking'),
    #erp side
    path('list/', views.booking_list, name='booking_list'),
    path('update/<int:pk>/<str:status>/', views.update_booking_status, name='update_booking_status'),
    path('convert/<int:pk>/', views.convert_to_invoice, name='convert_to_invoice'),
]
