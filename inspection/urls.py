from rest_framework.routers import DefaultRouter

from .views import (
    EnvironmentViewSet,
    HealthCheckViewSet,
    HealthStatisticViewSet,
    ServiceViewSet,
    TeamViewSet,
)


router = DefaultRouter()
router.register("environments", EnvironmentViewSet)
router.register("teams", TeamViewSet)
router.register("services", ServiceViewSet)
router.register("health-checks", HealthCheckViewSet)
router.register("health-statistics", HealthStatisticViewSet)

urlpatterns = router.urls
