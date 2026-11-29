from datetime import datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, OuterRef, Q, Subquery
from django.db.models.deletion import ProtectedError
from django.http import HttpResponseNotAllowed
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from .forms import EnvironmentForm, ServiceForm, TeamForm
from .models import Environment, HealthCheck, HealthStatistic, Service, Team
from .services import run_health_check


def _local_day_bounds(day):
    current_tz = timezone.get_current_timezone()
    start = timezone.make_aware(datetime.combine(day, time.min), current_tz)
    return start, start + timedelta(days=1)


def _service_queryset():
    latest_checks = HealthCheck.objects.filter(service=OuterRef("pk")).order_by("-checked_at")
    return Service.objects.select_related("environment", "team").annotate(
        latest_success=Subquery(latest_checks.values("is_success")[:1]),
        latest_status_code=Subquery(latest_checks.values("status_code")[:1]),
        latest_checked_at=Subquery(latest_checks.values("checked_at")[:1]),
    )


@login_required
def dashboard(request):
    today = timezone.localdate()
    today_start, today_end = _local_day_bounds(today)
    today_checks = HealthCheck.objects.filter(
        checked_at__gte=today_start,
        checked_at__lt=today_end,
    )
    check_total = today_checks.count()
    success_total = today_checks.filter(is_success=True).count()
    success_rate = round(success_total * 100 / check_total, 1) if check_total else 0

    trend = []
    for days_ago in range(6, -1, -1):
        day = today - timedelta(days=days_ago)
        start, end = _local_day_bounds(day)
        day_checks = HealthCheck.objects.filter(checked_at__gte=start, checked_at__lt=end)
        total = day_checks.count()
        successes = day_checks.filter(is_success=True).count()
        trend.append(
            {
                "label": day.strftime("%m/%d"),
                "total": total,
                "success": successes,
                "rate": round(successes * 100 / total, 1) if total else 0,
            }
        )

    environment_rows = []
    for environment in Environment.objects.annotate(
        service_count=Count("services"),
        active_count=Count("services", filter=Q(services__is_active=True)),
    ):
        percent = (
            round(environment.active_count * 100 / environment.service_count)
            if environment.service_count
            else 0
        )
        environment_rows.append(
            {
                "environment": environment,
                "service_count": environment.service_count,
                "active_count": environment.active_count,
                "percent": percent,
            }
        )

    context = {
        "service_count": Service.objects.count(),
        "active_service_count": Service.objects.filter(is_active=True).count(),
        "team_count": Team.objects.count(),
        "today_check_count": check_total,
        "today_success_rate": success_rate,
        "recent_checks": HealthCheck.objects.select_related(
            "service", "service__environment", "service__team"
        )[:8],
        "service_statuses": _service_queryset()[:6],
        "environment_rows": environment_rows,
        "trend": trend,
    }
    return render(request, "inspection/dashboard.html", context)


@login_required
def service_list(request):
    services = _service_queryset()
    keyword = request.GET.get("q", "").strip()
    environment_id = request.GET.get("environment", "")
    team_id = request.GET.get("team", "")
    active = request.GET.get("active", "")
    if keyword:
        services = services.filter(
            Q(name__icontains=keyword)
            | Q(base_url__icontains=keyword)
            | Q(team__name__icontains=keyword)
        )
    if environment_id:
        services = services.filter(environment_id=environment_id)
    if team_id:
        services = services.filter(team_id=team_id)
    if active in {"true", "false"}:
        services = services.filter(is_active=(active == "true"))

    context = {
        "services": Paginator(services, 12).get_page(request.GET.get("page")),
        "environments": Environment.objects.all(),
        "teams": Team.objects.all(),
        "filters": {
            "q": keyword,
            "environment": environment_id,
            "team": team_id,
            "active": active,
        },
    }
    return render(request, "inspection/service_list.html", context)


@login_required
def service_create(request):
    form = ServiceForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        service = form.save()
        messages.success(request, f"服务“{service.name}”已创建。")
        return redirect("web:service-list")
    return render(
        request,
        "inspection/entity_form.html",
        {
            "form": form,
            "title": "新增服务",
            "subtitle": "配置服务地址、巡检规则和加密调用 Token。",
            "cancel_url": reverse("web:service-list"),
        },
    )


@login_required
def service_update(request, pk):
    service = get_object_or_404(Service, pk=pk)
    form = ServiceForm(request.POST or None, instance=service)
    if request.method == "POST" and form.is_valid():
        service = form.save()
        messages.success(request, f"服务“{service.name}”已更新。")
        return redirect("web:service-list")
    return render(
        request,
        "inspection/entity_form.html",
        {
            "form": form,
            "title": "编辑服务",
            "subtitle": "Token 留空时保留当前加密内容。",
            "cancel_url": reverse("web:service-list"),
        },
    )


@login_required
def service_delete(request, pk):
    service = get_object_or_404(Service, pk=pk)
    if request.method == "POST":
        name = service.name
        service.delete()
        messages.success(request, f"服务“{name}”已删除。")
        return redirect("web:service-list")
    return render(
        request,
        "inspection/confirm_delete.html",
        {
            "object": service,
            "object_type": "服务",
            "cancel_url": reverse("web:service-list"),
        },
    )


@login_required
def service_health_check(request, pk):
    if request.method != "POST":
        return HttpResponseNotAllowed(["POST"])
    service = get_object_or_404(Service, pk=pk)
    try:
        result = run_health_check(service)
    except ValueError as exc:
        messages.error(request, str(exc))
    else:
        if result.is_success:
            messages.success(
                request,
                f"{service.name} 巡检成功：HTTP {result.status_code}，{result.response_time_ms} ms。",
            )
        else:
            messages.error(request, f"{service.name} 巡检失败：{result.error_message}")
    return redirect(request.POST.get("next") or "web:service-list")


@login_required
def team_list(request):
    teams = Team.objects.annotate(
        service_count=Count("services"),
        active_count=Count("services", filter=Q(services__is_active=True)),
    )
    return render(request, "inspection/team_list.html", {"teams": teams})


@login_required
def team_form(request, pk=None):
    team = get_object_or_404(Team, pk=pk) if pk else None
    form = TeamForm(request.POST or None, instance=team)
    if request.method == "POST" and form.is_valid():
        team = form.save()
        messages.success(request, f"团队“{team.name}”已保存。")
        return redirect("web:team-list")
    return render(
        request,
        "inspection/entity_form.html",
        {
            "form": form,
            "title": "编辑团队" if team else "新增团队",
            "subtitle": "维护服务负责人及职责范围。",
            "cancel_url": reverse("web:team-list"),
        },
    )


@login_required
def team_delete(request, pk):
    team = get_object_or_404(Team, pk=pk)
    if request.method == "POST":
        try:
            name = team.name
            team.delete()
            messages.success(request, f"团队“{name}”已删除。")
        except ProtectedError:
            messages.error(request, "该团队仍有关联服务，不能删除。")
        return redirect("web:team-list")
    return render(
        request,
        "inspection/confirm_delete.html",
        {
            "object": team,
            "object_type": "团队",
            "cancel_url": reverse("web:team-list"),
        },
    )


@login_required
def environment_list(request):
    environments = Environment.objects.annotate(
        service_count=Count("services"),
        active_count=Count("services", filter=Q(services__is_active=True)),
    )
    return render(
        request,
        "inspection/environment_list.html",
        {"environments": environments},
    )


@login_required
def environment_form(request, pk=None):
    environment = get_object_or_404(Environment, pk=pk) if pk else None
    form = EnvironmentForm(request.POST or None, instance=environment)
    if request.method == "POST" and form.is_valid():
        environment = form.save()
        messages.success(request, f"环境“{environment.name}”已保存。")
        return redirect("web:environment-list")
    return render(
        request,
        "inspection/entity_form.html",
        {
            "form": form,
            "title": "编辑环境" if environment else "新增环境",
            "subtitle": "维护 dev、test、prod 等部署环境。",
            "cancel_url": reverse("web:environment-list"),
        },
    )


@login_required
def environment_delete(request, pk):
    environment = get_object_or_404(Environment, pk=pk)
    if request.method == "POST":
        try:
            name = environment.name
            environment.delete()
            messages.success(request, f"环境“{name}”已删除。")
        except ProtectedError:
            messages.error(request, "该环境仍有关联服务或统计数据，不能删除。")
        return redirect("web:environment-list")
    return render(
        request,
        "inspection/confirm_delete.html",
        {
            "object": environment,
            "object_type": "环境",
            "cancel_url": reverse("web:environment-list"),
        },
    )


@login_required
def health_check_list(request):
    checks = HealthCheck.objects.select_related(
        "service", "service__environment", "service__team"
    )
    service_id = request.GET.get("service", "")
    result = request.GET.get("result", "")
    if service_id:
        checks = checks.filter(service_id=service_id)
    if result in {"success", "failed"}:
        checks = checks.filter(is_success=(result == "success"))
    context = {
        "checks": Paginator(checks, 20).get_page(request.GET.get("page")),
        "services": Service.objects.all(),
        "filters": {"service": service_id, "result": result},
    }
    return render(request, "inspection/health_check_list.html", context)


@login_required
def statistic_list(request):
    statistics = HealthStatistic.objects.select_related(
        "service", "environment", "team"
    )
    environment_id = request.GET.get("environment", "")
    team_id = request.GET.get("team", "")
    if environment_id:
        statistics = statistics.filter(environment_id=environment_id)
    if team_id:
        statistics = statistics.filter(team_id=team_id)
    context = {
        "statistics": Paginator(statistics, 20).get_page(request.GET.get("page")),
        "environments": Environment.objects.all(),
        "teams": Team.objects.all(),
        "filters": {"environment": environment_id, "team": team_id},
    }
    return render(request, "inspection/statistic_list.html", context)
