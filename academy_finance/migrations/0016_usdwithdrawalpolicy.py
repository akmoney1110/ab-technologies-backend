from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('academy_finance','0015_tuitionwaiver'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name='USDWithdrawalPolicy', fields=[('id',models.BigAutoField(primary_key=True,serialize=False,auto_created=True,verbose_name='ID')),('minimum',models.DecimalField(max_digits=18,decimal_places=2)),('maximum',models.DecimalField(max_digits=18,decimal_places=2)),('fee',models.DecimalField(max_digits=18,decimal_places=2)),('updated_at',models.DateTimeField(auto_now=True))]),
        migrations.CreateModel(name='USDWithdrawalPolicyEvent',fields=[('id',models.BigAutoField(primary_key=True,serialize=False,auto_created=True,verbose_name='ID')),('reason',models.TextField()),('before',models.JSONField()),('after',models.JSONField()),('created_at',models.DateTimeField(auto_now_add=True)),('actor',models.ForeignKey(to=settings.AUTH_USER_MODEL,on_delete=django.db.models.deletion.PROTECT,related_name='+'))]),
    ]
