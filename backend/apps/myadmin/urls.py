from django.urls import path, include
from rest_framework.routers import DefaultRouter
from . import views

router = DefaultRouter()
router.register(r'knowledge', views.KnowledgeDocumentViewSet, basename='knowledge')
router.register(r'digital_human', views.DigitalHumanConfigViewSet, basename='digital-human')
router.register(r'notifications', views.NotificationViewSet, basename='notification')

urlpatterns = [
    path('', include(router.urls)),
    path('report/', views.ReportView.as_view(), name='admin-report'),
    path('dashboard/', views.DashboardView.as_view(), name='admin-dashboard'),
    path('assistant/', views.AdminAssistantView.as_view(), name='admin-assistant'),
    path('feedback/', views.FeedbackListView.as_view(), name='admin-feedback'),
]