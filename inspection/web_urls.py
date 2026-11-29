from django.contrib.auth import views as auth_views
from django.urls import path

from . import web_views


app_name = "web"

urlpatterns = [
    path(
        "login/",
        auth_views.LoginView.as_view(template_name="registration/login.html"),
        name="login",
    ),
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("", web_views.dashboard, name="dashboard"),
    path("services/", web_views.service_list, name="service-list"),
    path("services/new/", web_views.service_create, name="service-create"),
    path("services/<int:pk>/edit/", web_views.service_update, name="service-update"),
    path("services/<int:pk>/delete/", web_views.service_delete, name="service-delete"),
    path(
        "services/<int:pk>/health-check/",
        web_views.service_health_check,
        name="service-health-check",
    ),
    path("teams/", web_views.team_list, name="team-list"),
    path("teams/new/", web_views.team_form, name="team-create"),
    path("teams/<int:pk>/edit/", web_views.team_form, name="team-update"),
    path("teams/<int:pk>/delete/", web_views.team_delete, name="team-delete"),
    path("environments/", web_views.environment_list, name="environment-list"),
    path("environments/new/", web_views.environment_form, name="environment-create"),
    path(
        "environments/<int:pk>/edit/",
        web_views.environment_form,
        name="environment-update",
    ),
    path(
        "environments/<int:pk>/delete/",
        web_views.environment_delete,
        name="environment-delete",
    ),
    path("health-checks/", web_views.health_check_list, name="health-check-list"),
    path("statistics/", web_views.statistic_list, name="statistic-list"),
]
