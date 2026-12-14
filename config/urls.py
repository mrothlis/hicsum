from django.conf import settings
from django.contrib import admin
from django.contrib.auth import views as auth_views
from django.urls import include, path

from hicsum.forms import ThrottledAdminLoginForm, ThrottledLoginForm

admin.site.site_header = "Hicsum administration"
admin.site.site_title = "Hicsum administration"
admin.site.login_form = ThrottledAdminLoginForm

urlpatterns = [
    path(
        "accounts/login/",
        auth_views.LoginView.as_view(authentication_form=ThrottledLoginForm),
        name="login",
    ),
    path("accounts/logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("admin/", admin.site.urls),
    path("", include("hicsum.urls")),
]

if settings.SSO_ENABLED:
    urlpatterns.insert(0, path("sso/", include("allauth.urls")))
