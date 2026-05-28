from django.urls import path
from . import views

urlpatterns = [
    path('start/', views.start_session, name='start_session'),
    path('stream/', views.stream_chat, name='stream_chat'),
    path('history/', views.chat_history, name='chat_history'),
    path('', views.text_chat, name='text_chat'),
]