from django.contrib import admin
from django.urls import path, include  # include is important here
from django.contrib.auth import views as auth_views


urlpatterns = [
    path('admin/', admin.site.urls),
    path('login/', auth_views.LoginView.as_view(template_name='login.html'), name='login'),

    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('erp/', include('inventory.urls')),
   # path('', include('booking.urls')),
    path('inventory/', include('inventory.urls')),
]
