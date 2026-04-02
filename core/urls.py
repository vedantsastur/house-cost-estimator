from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.HomeView.as_view(), name="home"),
    path("theme/toggle/", views.ToggleThemeView.as_view(), name="toggle_theme"),
]
