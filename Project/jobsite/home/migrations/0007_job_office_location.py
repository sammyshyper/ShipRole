from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('home', '0006_job_location')]

    operations = [
        migrations.AddField(model_name='job', name='office_address', field=models.CharField(blank=True, max_length=255)),
        migrations.AddField(model_name='job', name='office_pin_confirmed', field=models.BooleanField(default=False)),
    ]
