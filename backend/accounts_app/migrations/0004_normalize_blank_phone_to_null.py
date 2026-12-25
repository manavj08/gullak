from django.db import migrations


def blank_phones_to_null(apps, schema_editor):
    """
    Repair rows written before phone normalisation existed.

    A blank phone was stored as '' rather than NULL. Because the column is
    unique, the first such row occupied '' and every later registration that
    omitted the optional phone field failed with
    `UNIQUE constraint failed: accounts_app_user.phone`.

    Updating these to NULL both fixes the immediate collision and lets any
    number of future users leave the field blank, since NULLs are exempt from
    uniqueness. Done with a queryset update() so it can't trip the very
    constraint it's clearing.
    """
    User = apps.get_model('accounts_app', 'User')
    User.objects.filter(phone='').update(phone=None)


def noop_reverse(apps, schema_editor):
    """
    Intentionally irreversible in practice: turning NULLs back into '' would
    re-create the duplicate-key problem. Reversing this migration simply leaves
    the NULLs in place.
    """


class Migration(migrations.Migration):

    dependencies = [
        ('accounts_app', '0003_user_onboarding_dismissed'),
    ]

    operations = [
        migrations.RunPython(blank_phones_to_null, noop_reverse),
    ]
