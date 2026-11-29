from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


def default_expected_status_codes():
    return [200]


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        abstract = True


class Environment(TimeStampedModel):
    class Code(models.TextChoices):
        DEVELOPMENT = "dev", "开发环境"
        TESTING = "test", "测试环境"
        PRODUCTION = "prod", "生产环境"

    code = models.CharField(
        max_length=16,
        choices=Code.choices,
        unique=True,
        verbose_name="环境代码",
    )
    name = models.CharField(max_length=64, verbose_name="环境名称")
    description = models.TextField(blank=True, verbose_name="说明")

    class Meta:
        ordering = ["code"]
        verbose_name = "环境"
        verbose_name_plural = "环境"

    def __str__(self):
        return f"{self.name} ({self.code})"


class Team(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True, verbose_name="团队名称")
    description = models.TextField(blank=True, verbose_name="说明")

    class Meta:
        ordering = ["name"]
        verbose_name = "负责团队"
        verbose_name_plural = "负责团队"

    def __str__(self):
        return self.name


class Service(TimeStampedModel):
    name = models.CharField(max_length=120, unique=True, verbose_name="服务名称")
    environment = models.ForeignKey(
        Environment,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name="所属环境",
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.PROTECT,
        related_name="services",
        verbose_name="负责团队",
    )
    base_url = models.URLField(max_length=500, verbose_name="服务地址")
    health_path = models.CharField(
        max_length=255,
        default="/health",
        verbose_name="健康检查路径",
    )
    expected_status_codes = models.JSONField(
        default=default_expected_status_codes,
        verbose_name="预期状态码",
        help_text="例如：[200, 204]",
    )
    timeout_seconds = models.PositiveSmallIntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(60)],
        verbose_name="超时秒数",
    )
    encrypted_token = models.TextField(blank=True, editable=False, verbose_name="加密Token")
    token_last_rotated_at = models.DateTimeField(
        null=True,
        blank=True,
        verbose_name="Token最后轮换时间",
    )
    is_active = models.BooleanField(default=True, verbose_name="是否启用")

    class Meta:
        ordering = ["name"]
        verbose_name = "内网服务"
        verbose_name_plural = "内网服务"
        indexes = [
            models.Index(fields=["environment", "team", "is_active"]),
        ]

    def __str__(self):
        return self.name


class HealthCheck(models.Model):
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="health_checks",
        verbose_name="服务",
    )
    checked_at = models.DateTimeField(auto_now_add=True, verbose_name="巡检时间")
    is_success = models.BooleanField(verbose_name="是否成功")
    status_code = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        verbose_name="HTTP状态码",
    )
    response_time_ms = models.PositiveIntegerField(verbose_name="响应耗时毫秒")
    error_message = models.CharField(max_length=500, blank=True, verbose_name="错误信息")

    class Meta:
        ordering = ["-checked_at"]
        verbose_name = "健康巡检记录"
        verbose_name_plural = "健康巡检记录"
        indexes = [
            models.Index(fields=["service", "checked_at"]),
            models.Index(fields=["is_success", "checked_at"]),
        ]

    def __str__(self):
        result = "成功" if self.is_success else "失败"
        return f"{self.service} - {result} - {self.checked_at}"


class TokenRotation(models.Model):
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="token_rotations",
        verbose_name="服务",
    )
    encrypted_token = models.TextField(editable=False, verbose_name="加密Token")
    rotated_at = models.DateTimeField(auto_now_add=True, verbose_name="轮换时间")

    class Meta:
        ordering = ["-rotated_at"]
        verbose_name = "Token轮换记录"
        verbose_name_plural = "Token轮换记录"
        indexes = [models.Index(fields=["service", "rotated_at"])]

    def __str__(self):
        return f"{self.service} - {self.rotated_at}"


class HealthStatistic(models.Model):
    service = models.ForeignKey(
        Service,
        on_delete=models.CASCADE,
        related_name="health_statistics",
        verbose_name="服务",
    )
    environment = models.ForeignKey(
        Environment,
        on_delete=models.PROTECT,
        related_name="health_statistics",
        verbose_name="环境",
    )
    team = models.ForeignKey(
        Team,
        on_delete=models.PROTECT,
        related_name="health_statistics",
        verbose_name="团队",
    )
    period_start = models.DateTimeField(verbose_name="统计开始时间")
    period_end = models.DateTimeField(verbose_name="统计结束时间")
    total_checks = models.PositiveIntegerField(default=0, verbose_name="巡检总次数")
    success_count = models.PositiveIntegerField(default=0, verbose_name="成功次数")
    health_rate = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        verbose_name="健康率百分比",
    )
    generated_at = models.DateTimeField(auto_now=True, verbose_name="生成时间")

    class Meta:
        ordering = ["-period_end", "service__name"]
        verbose_name = "每日健康率统计"
        verbose_name_plural = "每日健康率统计"
        constraints = [
            models.UniqueConstraint(
                fields=["service", "period_start", "period_end"],
                name="unique_service_health_period",
            )
        ]
        indexes = [
            models.Index(fields=["environment", "team", "period_end"]),
        ]

    def __str__(self):
        return f"{self.service} - {self.period_start:%Y-%m-%d} - {self.health_rate}%"
