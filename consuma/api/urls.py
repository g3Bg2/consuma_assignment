from django.urls import path
from . import views

urlpatterns = [
    path('sync', views.sync_view, name='sync'),
    path('async', views.async_view, name='async'),
    path('requests', views.requests_list_view, name='requests-list'),
    path('requests/<uuid:id>', views.request_detail_view, name='request-detail'),
    path('healthz', views.healthz_view, name='healthz'),
]
