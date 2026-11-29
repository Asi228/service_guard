from django.db import migrations


def seed_environments(apps, schema_editor):
    environment = apps.get_model("inspection", "Environment")
    defaults = [
        ("dev", "开发环境"),
        ("test", "测试环境"),
        ("prod", "生产环境"),
    ]
    for code, name in defaults:
        environment.objects.get_or_create(code=code, defaults={"name": name})


def remove_seeded_environments(apps, schema_editor):
    environment = apps.get_model("inspection", "Environment")
    environment.objects.filter(code__in=["dev", "test", "prod"]).delete()


class Migration(migrations.Migration):
    dependencies = [("inspection", "0001_initial")]

    operations = [
        migrations.RunPython(seed_environments, remove_seeded_environments),
    ]
