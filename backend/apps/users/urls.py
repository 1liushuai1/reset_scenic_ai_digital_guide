from django.urls import path
from . import views
app_name = 'users'


urlpatterns = [
    path("login/",views.LoginView.as_view(),name="login"),
    path("register/",views.RegisterView.as_view(),name="register"),
    path("resetpwd/",views.ResetPwdView.as_view(),name="resetpwd"),
    path("profile/",views.UserProfileView.as_view(),name="profile"),
]