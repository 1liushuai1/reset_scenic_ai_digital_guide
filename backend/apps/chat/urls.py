from django.urls import path
from . import views

urlpatterns = [
    path('start/', views.start_session, name='start_session'),
    path('stream/', views.stream_chat, name='stream_chat'),
    path('vision/', views.vision_chat, name='vision_chat'),
    path('history/', views.chat_history, name='chat_history'),
    path('feedback/', views.chat_feedback, name='chat_feedback'),
    path('sessions/', views.session_list, name='session_list'),
    path('text-feedback/', views.text_feedback, name='text_feedback'),
]