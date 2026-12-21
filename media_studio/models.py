import uuid

from django.conf import settings
from django.db import models
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
)


class BaseRecord(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class JobStatus(models.TextChoices):
    QUEUED = "queued", "Queued"
    PROCESSING = "processing", "Processing"
    COMPLETED = "completed", "Completed"
    FAILED = "failed", "Failed"
    CANCELLED = "cancelled", "Cancelled"



# ACTIVE_MEDIA_MANAGER_V2
from django.db import models as lifecycle_models


class ActiveMediaManager(lifecycle_models.Manager):

    def get_queryset(self):
        return super().get_queryset().exclude(
            metadata__has_key="_studio_trashed_at"
        )


class MediaAsset(BaseRecord):

    class AssetType(models.TextChoices):
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"
        IMAGE = "image", "Image"
        SUBTITLE = "subtitle", "Subtitle"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_assets",
    )

    title = models.CharField(max_length=255)
    asset_type = models.CharField(
        max_length=20,
        choices=AssetType.choices,
    )

    storage_key = models.CharField(max_length=500)
    original_filename = models.CharField(max_length=255)
    mime_type = models.CharField(max_length=100, blank=True)

    file_size = models.PositiveBigIntegerField(default=0)
    duration = models.FloatField(default=0)
    width = models.PositiveIntegerField(default=0)
    height = models.PositiveIntegerField(default=0)
    frame_rate = models.FloatField(default=0)

    source_url = models.URLField(max_length=2000, blank=True)
    source_creator = models.CharField(max_length=255, blank=True)
    license_name = models.CharField(max_length=255, blank=True)
    license_evidence = models.TextField(blank=True)

    download_authorized = models.BooleanField(default=False)
    modification_authorized = models.BooleanField(default=False)
    redistribution_authorized = models.BooleanField(default=False)

    metadata = models.JSONField(default=dict, blank=True)


    objects = ActiveMediaManager()
    all_objects = lifecycle_models.Manager()

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "asset_type"]),
        ]

        default_manager_name = "objects"
        base_manager_name = "all_objects"

    def __str__(self):
        return self.title


class DownloadJob(BaseRecord):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_downloads",
    )

    source_url = models.URLField(max_length=2000)
    title = models.CharField(max_length=255, blank=True)

    quality = models.CharField(max_length=30, default="1080")
    output_format = models.CharField(max_length=20, default="mp4")

    status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        default=JobStatus.QUEUED,
    )

    progress = models.FloatField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    downloaded_bytes = models.PositiveBigIntegerField(default=0)
    total_bytes = models.PositiveBigIntegerField(default=0)
    speed = models.FloatField(default=0)
    eta_seconds = models.PositiveIntegerField(default=0)

    authorization_confirmed = models.BooleanField(default=False)
    authorization_evidence = models.TextField(blank=True)

    task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)

    asset = models.ForeignKey(
        MediaAsset,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "status"]),
        ]


class BrandTemplate(BaseRecord):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_brand_templates",
    )

    name = models.CharField(max_length=255)
    organization = models.CharField(max_length=255, blank=True)
    tagline = models.CharField(max_length=255, blank=True)

    primary_color = models.CharField(max_length=20, default="#101D35")
    secondary_color = models.CharField(max_length=20, default="#D5B36A")
    text_color = models.CharField(max_length=20, default="#FFFFFF")

    logo = models.ForeignKey(
        MediaAsset,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    intro_duration = models.FloatField(default=5)
    outro_duration = models.FloatField(default=5)

    intro_config = models.JSONField(default=dict, blank=True)
    outro_config = models.JSONField(default=dict, blank=True)
    watermark_config = models.JSONField(default=dict, blank=True)

    is_academy_template = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class MediaProject(BaseRecord):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_projects",
    )

    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)

    width = models.PositiveIntegerField(default=1920)
    height = models.PositiveIntegerField(default=1080)
    frame_rate = models.PositiveIntegerField(default=30)

    background_color = models.CharField(
        max_length=20,
        default="#000000",
    )

    brand_template = models.ForeignKey(
        BrandTemplate,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
    )

    academy_mode = models.BooleanField(default=False)
    academy_form = models.CharField(max_length=30, blank=True)
    academy_term = models.CharField(max_length=30, blank=True)
    academy_lesson = models.CharField(max_length=255, blank=True)

    revision = models.PositiveIntegerField(default=1)
    editor_state = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-updated_at"]

    def __str__(self):
        return self.title


class TimelineTrack(BaseRecord):

    class TrackType(models.TextChoices):
        VIDEO = "video", "Video"
        AUDIO = "audio", "Audio"
        TEXT = "text", "Text"
        IMAGE = "image", "Image"
        SUBTITLE = "subtitle", "Subtitle"

    project = models.ForeignKey(
        MediaProject,
        on_delete=models.CASCADE,
        related_name="tracks",
    )

    name = models.CharField(max_length=100)

    track_type = models.CharField(
        max_length=20,
        choices=TrackType.choices,
    )

    position = models.PositiveIntegerField(default=0)
    muted = models.BooleanField(default=False)
    locked = models.BooleanField(default=False)
    visible = models.BooleanField(default=True)

    volume = models.FloatField(
        default=1,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(2),
        ],
    )

    class Meta:
        ordering = ["position"]


class TimelineClip(BaseRecord):

    track = models.ForeignKey(
        TimelineTrack,
        on_delete=models.CASCADE,
        related_name="clips",
    )

    asset = models.ForeignKey(
        MediaAsset,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
    )

    title = models.CharField(max_length=255, blank=True)

    timeline_start = models.FloatField(
        default=0,
        validators=[MinValueValidator(0)],
    )

    source_start = models.FloatField(
        default=0,
        validators=[MinValueValidator(0)],
    )

    source_end = models.FloatField(
        default=0,
        validators=[MinValueValidator(0)],
    )

    duration = models.FloatField(
        default=5,
        validators=[MinValueValidator(0.001)],
    )

    speed = models.FloatField(
        default=1,
        validators=[
            MinValueValidator(0.25),
            MaxValueValidator(4),
        ],
    )

    volume = models.FloatField(
        default=1,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(2),
        ],
    )

    opacity = models.FloatField(
        default=1,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(1),
        ],
    )

    transform = models.JSONField(default=dict, blank=True)
    effects = models.JSONField(default=list, blank=True)
    content = models.JSONField(default=dict, blank=True)
    transition = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["timeline_start"]


class ExportJob(BaseRecord):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_exports",
    )

    project = models.ForeignKey(
        MediaProject,
        on_delete=models.CASCADE,
        related_name="exports",
    )

    status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        default=JobStatus.QUEUED,
    )

    output_format = models.CharField(max_length=20, default="mp4")
    resolution = models.CharField(max_length=20, default="1080p")
    video_codec = models.CharField(max_length=30, default="libx264")
    audio_codec = models.CharField(max_length=30, default="aac")

    progress = models.FloatField(
        default=0,
        validators=[
            MinValueValidator(0),
            MaxValueValidator(100),
        ],
    )

    output_storage_key = models.CharField(max_length=500, blank=True)
    output_size = models.PositiveBigIntegerField(default=0)

    project_snapshot = models.JSONField(default=dict, blank=True)
    render_settings = models.JSONField(default=dict, blank=True)

    task_id = models.CharField(max_length=255, blank=True)
    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class MediaActivity(BaseRecord):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_activity",
    )

    action = models.CharField(max_length=100)
    resource_type = models.CharField(max_length=100, blank=True)
    resource_id = models.CharField(max_length=100, blank=True)
    details = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "Media activities"


# SUBTITLE_TRANSCRIPTION_MODEL_V1

class TranscriptionJob(BaseRecord):

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="studio_transcriptions",
    )

    asset = models.ForeignKey(
        MediaAsset,
        on_delete=models.PROTECT,
        related_name="transcription_jobs",
    )

    status = models.CharField(
        max_length=20,
        choices=JobStatus.choices,
        default="queued",
        db_index=True,
    )

    model_name = models.CharField(
        max_length=20,
        default="base",
    )

    requested_language = models.CharField(
        max_length=20,
        blank=True,
    )

    detected_language = models.CharField(
        max_length=20,
        blank=True,
    )

    language_probability = models.FloatField(default=0)

    progress = models.FloatField(default=0)

    duration = models.FloatField(default=0)

    captions = models.JSONField(
        default=list,
        blank=True,
    )

    task_id = models.CharField(
        max_length=255,
        blank=True,
    )

    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    finished_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["owner", "status"]),
        ]

    def __str__(self):
        return f"{self.asset.title} - {self.status}"


# ACADEMY_PRODUCTION_STUDIO_V1

class AcademyProductionProject(BaseRecord):

    owner = models.ForeignKey(
        "authentication.User",
        on_delete=models.CASCADE,
        related_name="academy_production_projects",
    )

    academic_lesson = models.ForeignKey(
        "learning.AcademicLesson",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    professional_lesson = models.ForeignKey(
        "learning.Lesson",
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="+",
    )

    title = models.CharField(max_length=255)

    curriculum_snapshot = models.JSONField(default=dict)

    status = models.CharField(
        max_length=24,
        choices=[
            ("draft", "Draft"),
            ("production", "In Production"),
            ("review", "Under Review"),
            ("approved", "Approved"),
            ("ready", "Ready to Publish"),
        ],
        default="draft",
    )

    objectives = models.TextField(blank=True)
    teaching_script = models.TextField(blank=True)
    narration_script = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    storyboard = models.JSONField(default=list)
    checklist = models.JSONField(default=dict)

    assets = models.ManyToManyField(
        "MediaAsset",
        blank=True,
        related_name="academy_productions",
    )

    video_projects = models.ManyToManyField(
        "MediaProject",
        blank=True,
        related_name="academy_productions",
    )

    revision = models.PositiveIntegerField(default=1)

    class Meta:

        ordering = ["-updated_at"]

        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(academic_lesson__isnull=True)
                    | models.Q(professional_lesson__isnull=True)
                ),
                name="studio_production_single_lesson_type",
            ),
            models.UniqueConstraint(
                fields=["owner", "academic_lesson"],
                condition=models.Q(
                    academic_lesson__isnull=False
                ),
                name="studio_unique_academic_production",
            ),
            models.UniqueConstraint(
                fields=["owner", "professional_lesson"],
                condition=models.Q(
                    professional_lesson__isnull=False
                ),
                name="studio_unique_professional_production",
            ),
        ]

    def __str__(self):
        return self.title


# ACADEMY_PRODUCTION_JOBS_V1

class AcademyProductionJob(BaseRecord):

    project = models.ForeignKey(
        AcademyProductionProject,
        on_delete=models.CASCADE,
        related_name="production_jobs",
    )

    kind = models.CharField(
        max_length=30,
        choices=[
            ("script", "Teaching Script"),
            ("scene", "Educational Scene"), ("assembly", "Complete Lesson Assembly"), ("textbook", "Textbook Production"),
        ],
    )

    status = models.CharField(
        max_length=20,
        choices=[
            ("queued", "Queued"),
            ("processing", "Processing"),
            ("completed", "Completed"),
            ("failed", "Failed"),
            ("cancelled", "Cancelled"),
        ],
        default="queued",
        db_index=True,
    )

    expected_revision = models.PositiveIntegerField()

    parameters = models.JSONField(default=dict)

    result = models.JSONField(default=dict)

    progress = models.PositiveIntegerField(default=0)

    stage = models.CharField(
        max_length=150,
        default="Waiting for production",
    )

    task_id = models.CharField(
        max_length=255,
        blank=True,
    )

    error_message = models.TextField(blank=True)

    started_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    finished_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

        constraints = [
            models.UniqueConstraint(
                fields=["project"],
                condition=models.Q(
                    status__in=["queued", "processing"]
                ),
                name="unique_active_academy_job",
            )
        ]

    def __str__(self):
        return f"{self.project.title} - {self.kind}"


# EDUCATIONAL_DOCUMENT_MODELS_V1

from .document_models import (
    EducationalDocument,
    EducationalDocumentVersion,
    EducationalDocumentExport,
)

# OFFICIAL_TEXTBOOK_PUBLICATION_V1
from .publication_models import (
    EducationalPublication,
    EducationalPublicationEvent,
)


# EDUCATIONAL_PRESENTATION_MODEL_V1
from .presentation_models import EducationalPresentation


# PERSISTENT_EDUCATIONAL_BATCH_V1
from .batch_models import EducationalBatch
