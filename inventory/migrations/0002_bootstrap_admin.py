import os
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.core.validators import RegexValidator
from django.db import migrations


def bootstrap(apps, schema_editor):
    username = os.getenv("DJANGO_SUPERUSER_USERNAME", "")
    password = os.getenv("DJANGO_SUPERUSER_PASSWORD", "")
    if not username and not password:
        return
    if not username or not password or len(username) > 150:
        raise RuntimeError("Configure both initial administrator variables")
    RegexValidator(r"^[a-zA-Z0-9_.@+-]+$")(username)
    User = apps.get_model("auth", "User")
    manager = User.objects.using(schema_editor.connection.alias)
    if manager.filter(username=username).exists():
        raise RuntimeError("Initial administrator already exists; refusing overwrite")
    user = User(username=username, is_staff=True, is_superuser=True, is_active=True)
    validate_password(password, user=user)
    user.password = make_password(password)
    user.save(using=schema_editor.connection.alias)


class Migration(migrations.Migration):
    dependencies = [("inventory", "0001_initial"), ("auth", "0012_alter_user_first_name_max_length")]
    operations = [migrations.RunPython(bootstrap, migrations.RunPython.noop)]
