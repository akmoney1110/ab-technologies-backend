from django.db import migrations, models
from django.db.models import Q
import django.db.models.deletion
class Migration(migrations.Migration):
    dependencies=[('learning','0036_professionalentranceattempt_answers')]
    operations=[
        migrations.RemoveConstraint(model_name='academyinvoice',name='academy_one_billable_invoice'),
        migrations.AddField(model_name='academyinvoice',name='installment',field=models.PositiveSmallIntegerField(default=1)),
        migrations.AddField(model_name='academyinvoice',name='plan',field=models.CharField(max_length=12,default='FULL',choices=[('FULL','Full'),('FLEXIBLE','70/30')])),
        migrations.AlterField(model_name='academyinvoice',name='quote',field=models.ForeignKey(to='learning.academyadmissionquote',on_delete=django.db.models.deletion.PROTECT)),
        migrations.AddConstraint(model_name='academyinvoice',constraint=models.UniqueConstraint(fields=['application','installment'],condition=Q(status__in=['OPEN','PAID']),name='academy_one_billable_installment')),
    ]
