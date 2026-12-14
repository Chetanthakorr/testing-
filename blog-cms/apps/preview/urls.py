from django.urls import path
from . import views
app_name = 'preview'
urlpatterns = [
    path('assets/<path:path>', views.preview_asset, name='asset'),
    path('<int:pk>/', views.preview_article, name='preview'),
]
