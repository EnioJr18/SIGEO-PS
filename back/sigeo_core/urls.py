from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/admin/privacy-requests/', include('apps.users.admin_urls')),
    path('api/users/', include('apps.users.urls')),
    path('api/eventos/', include('apps.events.urls')),
    path('api/ai/', include('apps.ai_integration.urls')),
]
