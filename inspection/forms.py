from django import forms
from django.db import transaction
from django.utils import timezone

from .models import Environment, Service, Team, TokenRotation
from .security import encrypt_token


class StyledModelForm(forms.ModelForm):
    """Apply consistent frontend classes without coupling models to presentation."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxInput):
                widget.attrs.setdefault("class", "form-check-input")
            else:
                widget.attrs.setdefault("class", "form-control")


class ServiceForm(StyledModelForm):
    token = forms.CharField(
        label="巡检调用 Token",
        required=False,
        strip=False,
        widget=forms.PasswordInput(
            attrs={
                "autocomplete": "new-password",
                "placeholder": "输入后将加密保存",
            },
            render_value=False,
        ),
        help_text="编辑时留空表示不修改现有 Token。",
    )
    expected_status_codes = forms.CharField(
        label="预期状态码",
        initial="200",
        help_text="多个状态码用英文逗号分隔，例如 200,204。",
        widget=forms.TextInput(attrs={"placeholder": "200,204"}),
    )

    class Meta:
        model = Service
        fields = [
            "name",
            "environment",
            "team",
            "base_url",
            "health_path",
            "expected_status_codes",
            "timeout_seconds",
            "token",
            "is_active",
        ]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "例如：订单服务"}),
            "base_url": forms.URLInput(
                attrs={"placeholder": "https://orders.internal.example.com"}
            ),
            "health_path": forms.TextInput(attrs={"placeholder": "/health"}),
            "timeout_seconds": forms.NumberInput(attrs={"min": 1, "max": 60}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["environment"].queryset = Environment.objects.all()
        self.fields["team"].queryset = Team.objects.all()
        if self.instance and self.instance.pk:
            self.initial["expected_status_codes"] = ",".join(
                str(code) for code in self.instance.expected_status_codes
            )
        else:
            self.fields["token"].required = True
            self.fields["token"].help_text = "创建服务时必须提供，系统只保存加密内容。"

    def clean_expected_status_codes(self):
        raw_value = self.cleaned_data["expected_status_codes"]
        try:
            codes = sorted({int(item.strip()) for item in raw_value.split(",") if item.strip()})
        except ValueError as exc:
            raise forms.ValidationError("状态码必须是用英文逗号分隔的整数。") from exc
        if not codes:
            raise forms.ValidationError("至少需要填写一个预期状态码。")
        if any(code < 100 or code > 599 for code in codes):
            raise forms.ValidationError("HTTP 状态码必须在 100 到 599 之间。")
        return codes

    @transaction.atomic
    def save(self, commit=True):
        service = super().save(commit=False)
        token = self.cleaned_data.get("token")
        if token:
            encrypted_token = encrypt_token(token)
            service.encrypted_token = encrypted_token
            service.token_last_rotated_at = timezone.now()
        if commit:
            service.save()
            self.save_m2m()
            if token:
                TokenRotation.objects.create(
                    service=service,
                    encrypted_token=service.encrypted_token,
                )
        return service


class TeamForm(StyledModelForm):
    class Meta:
        model = Team
        fields = ["name", "description"]
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "例如：平台运维团队"}),
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "团队职责说明"}),
        }


class EnvironmentForm(StyledModelForm):
    class Meta:
        model = Environment
        fields = ["code", "name", "description"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4, "placeholder": "环境说明"}),
        }
