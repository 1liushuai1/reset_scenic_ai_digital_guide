from django.urls import path
from . import views

urlpatterns = [
    path('checkin/', views.CheckinCreateView.as_view(), name='heatmap-checkin'),
    path('checkin/batch/', views.CheckinBatchCreateView.as_view(), name='heatmap-checkin-batch'),
    path('checkin/batch/undo/', views.CheckinBatchUndoView.as_view(), name='heatmap-checkin-batch-undo'),
    path('checkins/', views.CheckinListView.as_view(), name='heatmap-checkin-list'),
    path('checkins/public/', views.CheckinPublicListView.as_view(), name='heatmap-checkin-public'),
    path('checkins/clear/', views.CheckinClearView.as_view(), name='heatmap-checkin-clear'),
    path('analyze/', views.HeatmapAnalyzeView.as_view(), name='heatmap-analyze'),
]
