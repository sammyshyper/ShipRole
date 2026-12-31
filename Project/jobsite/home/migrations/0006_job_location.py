from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('home', '0005_job_skills')]

    operations = [
        migrations.AddField(model_name='job', name='city', field=models.CharField(blank=True, max_length=100)),
        migrations.AddField(model_name='job', name='state', field=models.CharField(blank=True, max_length=2)),
        migrations.AddField(model_name='job', name='latitude', field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
        migrations.AddField(model_name='job', name='longitude', field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True)),
    ]
