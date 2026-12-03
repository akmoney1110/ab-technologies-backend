from django.db import migrations, models
class Migration(migrations.Migration):
    dependencies = [('learning','0037_tuition_installments')]
    operations = [
        migrations.AddField(model_name='academypaymenttransaction',name='environment',field=models.CharField(max_length=8,default='LEGACY',choices=[('LEGACY','Legacy'),('TEST','Test'),('LIVE','Live')])),
        migrations.AddField(model_name='academypaymenttransaction',name='checkout_reference',field=models.CharField(max_length=80,unique=True,null=True,blank=True)),
        migrations.AddField(model_name='academypaymenttransaction',name='checkout_url',field=models.URLField(max_length=1000,blank=True,default='')),
    ]
