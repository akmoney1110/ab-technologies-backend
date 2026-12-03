import django.db.models.deletion
import django.utils.timezone
from django.conf import settings
from django.db import migrations, models


def copy_announcement_level(apps, schema_editor):
    """
    Preserve the academic level associated with each announcement
    before removing its old academic_class relationship.
    """
    Announcement = apps.get_model(
        "learning",
        "AcademicClassAnnouncement",
    )

    for announcement in Announcement.objects.select_related(
    	"academic_class"
	).order_by().iterator():

        announcement.level_id = announcement.academic_class.level_id

        announcement.save(update_fields=["level"])


class Migration(migrations.Migration):

    dependencies = [
        ("learning", "0004_academiclessondiscussion_and_more"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [

        migrations.AlterModelOptions(
            name="academicclassannouncement",
            options={
                "ordering": [
                    "-is_pinned",
                    "-published_at",
                    "-created_at",
                ],
                "verbose_name": "Academic Announcement",
                "verbose_name_plural": "Academic Announcements",
            },
        ),

        # Add level temporarily as nullable.
        migrations.AddField(
            model_name="academicclassannouncement",
            name="level",
            field=models.ForeignKey(
                null=True,
                blank=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="announcements",
                to="learning.academiclevel",
            ),
        ),

        # Copy the level from the existing academic class.
        migrations.RunPython(
            copy_announcement_level,
            migrations.RunPython.noop,
        ),

        # Make level required after copying existing data.
        migrations.AlterField(
            model_name="academicclassannouncement",
            name="level",
            field=models.ForeignKey(
                on_delete=django.db.models.deletion.CASCADE,
                related_name="announcements",
                to="learning.academiclevel",
            ),
        ),

        # Remove the old relationship only after copying its data.
        migrations.RemoveField(
            model_name="academicclassannouncement",
            name="academic_class",
        ),

        migrations.AddField(
            model_name="academicclassannouncement",
            name="academic_year",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="announcements",
                to="learning.academicyear",
            ),
        ),

        migrations.AddField(
            model_name="academicclassannouncement",
            name="announcement_type",
            field=models.CharField(
                choices=[
                    ("GENERAL", "General Announcement"),
                    ("ACADEMIC", "Academic Notice"),
                    ("EXAM", "Examination"),
                    ("ASSIGNMENT", "Assignment"),
                    ("EVENT", "School Event"),
                    ("URGENT", "Urgent Notice"),
                    ("HOLIDAY", "Holiday"),
                    ("OTHER", "Other"),
                ],
                db_index=True,
                default="GENERAL",
                max_length=20,
            ),
        ),

        # Use a valid temporary timestamp for existing rows.
        migrations.AddField(
            model_name="academicclassannouncement",
            name="created_at",
            field=models.DateTimeField(
                auto_now_add=True,
                default=django.utils.timezone.now,
            ),
            preserve_default=False,
        ),

        migrations.AddField(
            model_name="academicclassannouncement",
            name="curriculum",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="announcements",
                to="learning.curriculumversion",
            ),
        ),

        migrations.AddField(
            model_name="academicclassannouncement",
            name="scheduled_at",
            field=models.DateTimeField(
                blank=True,
                null=True,
            ),
        ),

        migrations.AddField(
            model_name="academicclassannouncement",
            name="updated_at",
            field=models.DateTimeField(
                auto_now=True,
            ),
        ),

        migrations.AlterField(
            model_name="academicclassannouncement",
            name="attachment",
            field=models.FileField(
                blank=True,
                null=True,
                upload_to="academic/announcements/%Y/%m/",
            ),
        ),

        migrations.AlterField(
            model_name="academicclassannouncement",
            name="is_pinned",
            field=models.BooleanField(
                db_index=True,
                default=False,
            ),
        ),

        migrations.AlterField(
            model_name="academicclassannouncement",
            name="is_published",
            field=models.BooleanField(
                db_index=True,
                default=False,
            ),
        ),

        migrations.AlterField(
            model_name="academicclassannouncement",
            name="published_at",
            field=models.DateTimeField(
                blank=True,
                null=True,
            ),
        ),

        migrations.AddIndex(
            model_name="academicclassannouncement",
            index=models.Index(
                fields=["level", "is_published"],
                name="acad_ann_level_pub_idx",
            ),
        ),

        migrations.AddIndex(
            model_name="academicclassannouncement",
            index=models.Index(
                fields=["academic_year", "curriculum"],
                name="acad_ann_year_curr_idx",
            ),
        ),

        migrations.AddIndex(
            model_name="academicclassannouncement",
            index=models.Index(
                fields=["scheduled_at", "expires_at"],
                name="acad_ann_schedule_idx",
            ),
        ),
    ]
