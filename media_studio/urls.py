from django.urls import path

from media_studio.api.health import MediaStudioHealthView

from media_studio.api.assets import (
    MediaAssetListView,
    MediaAssetUploadView,
    MediaAssetFileView,
)

from media_studio.api.editor import MediaProcessingView

from media_studio.api.exports import (
    ExportListView,
    ExportDetailView,
    ExportFileView,
)

app_name = "media_studio"

urlpatterns = [
    path(
        "health/",
        MediaStudioHealthView.as_view(),
        name="health",
    ),
    path(
        "assets/",
        MediaAssetListView.as_view(),
        name="assets",
    ),
    path(
        "assets/upload/",
        MediaAssetUploadView.as_view(),
        name="upload",
    ),
    path(
        "assets/<uuid:asset_id>/file/",
        MediaAssetFileView.as_view(),
        name="asset-file",
    ),
    path(
        "process/",
        MediaProcessingView.as_view(),
        name="process",
    ),
    path(
        "exports/",
        ExportListView.as_view(),
        name="exports",
    ),
    path(
        "exports/<uuid:job_id>/",
        ExportDetailView.as_view(),
        name="export-detail",
    ),
    path(
        "exports/<uuid:job_id>/file/",
        ExportFileView.as_view(),
        name="export-file",
    ),
]


# MEDIA_DOWNLOAD_URLS_V1

from media_studio.api.downloads import (
    DownloadListView,
    DownloadDetailView,
)

urlpatterns += [
    path(
        "downloads/",
        DownloadListView.as_view(),
        name="downloads",
    ),
    path(
        "downloads/<uuid:job_id>/",
        DownloadDetailView.as_view(),
        name="download-detail",
    ),
]


# MEDIA_PROVIDER_INSPECTION_V1

from media_studio.api.inspection import (
    MediaInspectionView,
)

urlpatterns += [
    path(
        "inspect/",
        MediaInspectionView.as_view(),
        name="inspect",
    ),
]


# MEDIA_STREAMING_V1

from media_studio.api.streaming import (
    MediaStreamTicketView,
    MediaStreamView,
)

urlpatterns += [
    path(
        "assets/<uuid:asset_id>/stream-ticket/",
        MediaStreamTicketView.as_view(),
        name="media-studio-stream-ticket",
    ),
    path(
        "assets/<uuid:asset_id>/stream/",
        MediaStreamView.as_view(),
        name="media-studio-stream",
    ),
]


# MEDIA_PROJECT_API_V1

from media_studio.api.projects import (
    ProjectListView,
    ProjectDetailView,
    ProjectDuplicateView,
)

urlpatterns += [
    path(
        "projects/",
        ProjectListView.as_view(),
        name="studio-projects",
    ),
    path(
        "projects/<uuid:project_id>/",
        ProjectDetailView.as_view(),
        name="studio-project-detail",
    ),
    path(
        "projects/<uuid:project_id>/duplicate/",
        ProjectDuplicateView.as_view(),
        name="studio-project-duplicate",
    ),
]


# ENHANCED_RENDER_API_V1

from media_studio.api.rendering import EditorRenderView

urlpatterns += [
    path(
        "editor/render/",
        EditorRenderView.as_view(),
        name="studio-editor-render",
    ),
]


# GRAPHIC_UPLOAD_V1

from media_studio.api.graphics import GraphicUploadView

urlpatterns += [
    path(
        "graphics/upload/",
        GraphicUploadView.as_view(),
        name="studio-graphic-upload",
    ),
]


# AUDIO_UPLOAD_V1

from media_studio.api.audio_upload import AudioUploadView

urlpatterns += [
    path(
        "audio/upload/",
        AudioUploadView.as_view(),
        name="studio-audio-upload",
    ),
]


# SAVE_SEGMENT_API_V1

from media_studio.api.segments import (
    SaveExportToLibraryView,
)

urlpatterns += [
    path(
        "exports/<uuid:job_id>/save-to-library/",
        SaveExportToLibraryView.as_view(),
        name="save-export-to-library",
    ),
]


# SUBTITLE_API_V1

from media_studio.api.subtitles import (
    TranscriptionListView,
    TranscriptionDetailView,
    TranscriptionCancelView,
    SubtitleDownloadView,
)

urlpatterns += [
    path(
        "transcriptions/",
        TranscriptionListView.as_view(),
        name="studio-transcriptions",
    ),
    path(
        "transcriptions/<uuid:job_id>/",
        TranscriptionDetailView.as_view(),
        name="studio-transcription-detail",
    ),
    path(
        "transcriptions/<uuid:job_id>/cancel/",
        TranscriptionCancelView.as_view(),
        name="studio-transcription-cancel",
    ),
    path(
        "transcriptions/<uuid:job_id>/download/<str:output_format>/",
        SubtitleDownloadView.as_view(),
        name="studio-subtitle-download",
    ),
]


# PROFESSIONAL_IMAGE_STUDIO_V1

from media_studio.api.image_studio import (
    ImageCapabilitiesView,
    ImageEditView,
)

urlpatterns += [
    path(
        "images/capabilities/",
        ImageCapabilitiesView.as_view(),
        name="studio-image-capabilities",
    ),
    path(
        "images/edit/",
        ImageEditView.as_view(),
        name="studio-image-edit",
    ),
]


# IMAGE_PREVIEW_API_V1

from media_studio.api.image_preview import ImagePreviewView

urlpatterns += [
    path(
        "images/preview/",
        ImagePreviewView.as_view(),
        name="studio-image-preview",
    ),
]


# INTELLIGENT_IMAGE_API_V1

from media_studio.api.intelligent_images import (
    IntelligentImageView,
)

urlpatterns += [
    path(
        "images/intelligent/",
        IntelligentImageView.as_view(),
        name="studio-intelligent-image",
    ),
]


# ACADEMY_PRODUCTION_API_V1

from media_studio.api.academy_production import (
    CurriculumView,
    CurriculumChildrenView,
    ProductionListView,
    ProductionDetailView,
)

urlpatterns += [
    path(
        "academy/curriculum/",
        CurriculumView.as_view(),
    ),
    path(
        "academy/curriculum/<str:resource>/<int:parent_id>/",
        CurriculumChildrenView.as_view(),
    ),
    path(
        "academy/productions/",
        ProductionListView.as_view(),
    ),
    path(
        "academy/productions/<uuid:project_id>/",
        ProductionDetailView.as_view(),
    ),
]


# ACADEMY_SCENE_PRODUCTION_V1

from media_studio.api.academy_scenes import (
    AcademySceneProductionView,
)

urlpatterns += [
    path(
        "academy/productions/<uuid:project_id>/produce-scene/",
        AcademySceneProductionView.as_view(),
    ),
]


# ACADEMY_BACKGROUND_JOBS_V1

from media_studio.api.academy_jobs import (
    AcademyCapabilitiesView,
    AcademyJobListView,
    AcademyJobDetailView,
    AcademyJobCancelView,
)

urlpatterns += [
    path(
        "academy/intelligence/",
        AcademyCapabilitiesView.as_view(),
    ),
    path(
        "academy/productions/<uuid:project_id>/jobs/",
        AcademyJobListView.as_view(),
    ),
    path(
        "academy/jobs/<uuid:job_id>/",
        AcademyJobDetailView.as_view(),
    ),
    path(
        "academy/jobs/<uuid:job_id>/cancel/",
        AcademyJobCancelView.as_view(),
    ),
]


# EDUCATIONAL_DOCUMENT_ROUTES_V1

from media_studio.api import educational_documents as docs

urlpatterns += [
    path(
        "academy/productions/<uuid:project_id>/documents/",
        docs.DocumentListView.as_view(),
    ),
    path(
        "academy/documents/<uuid:document_id>/",
        docs.DocumentDetailView.as_view(),
    ),
    path(
        "academy/documents/<uuid:document_id>/versions/",
        docs.DocumentVersionsView.as_view(),
    ),
    path(
        "academy/documents/<uuid:document_id>/illustrations/<int:index>/",
        docs.DocumentIllustrationView.as_view(),
    ),
    path(
        "academy/documents/<uuid:document_id>/exports/",
        docs.DocumentExportsView.as_view(),
    ),
    path(
        "academy/document-exports/<uuid:export_id>/file/",
        docs.DocumentExportFileView.as_view(),
    ),
]


# AUTOMATIC_TEXTBOOK_API_V1

from media_studio.api.textbook_production import (
    TextbookProductionView,
)

urlpatterns += [
    path(
        "academy/productions/<uuid:project_id>/textbook-jobs/",
        TextbookProductionView.as_view(),
    ),
]


# CENTRAL_DOCUMENT_LIBRARY_V1

from media_studio.api.document_library import (
    DocumentLibraryView,
)

urlpatterns += [
    path(
        "academy/document-library/",
        DocumentLibraryView.as_view(),
    ),
]


# PROTECTED_TEXTBOOK_DELIVERY_V1
from django.urls import path
from .api.publication_delivery import PublishedTextbookDownload

urlpatterns += [
    path(
        "academy/publications/<uuid:publication_id>/download/",
        PublishedTextbookDownload.as_view(),
        name="published-textbook-download",
    ),
]


# EDUCATIONAL_PRESENTATION_API_V1
from .api.educational_presentations import (
    PresentationView,
    PresentationDownload,
)

urlpatterns += [
    path(
        "academy/documents/<uuid:document_id>/presentations/",
        PresentationView.as_view(),
    ),
    path(
        "academy/presentations/<uuid:presentation_id>/file/",
        PresentationDownload.as_view(),
    ),
]


# PERSISTENT_BATCH_API_V1
from .api.educational_batches import (
    BatchListView,
    BatchDetailView,
    BatchCancelView,
)

urlpatterns += [
    path(
        "academy/batches/",
        BatchListView.as_view(),
    ),
    path(
        "academy/batches/<uuid:batch_id>/",
        BatchDetailView.as_view(),
    ),
    path(
        "academy/batches/<uuid:batch_id>/cancel/",
        BatchCancelView.as_view(),
    ),
]


# PUBLICATION_MANAGEMENT_API_V1
from .api.publication_management import (
    PublicationManagementView,
)

urlpatterns += [
    path(
        "academy/documents/<uuid:document_id>/publication/",
        PublicationManagementView.as_view(),
    ),
]


# STUDIO_SESSION_AUTHENTICATION_V1
from .studio_authentication import (
    StudioSessionAuthentication,
)

from .api.studio_auth import (
    StudioCSRFView,
    StudioLoginView,
    StudioSessionView,
    StudioLogoutView,
)

from rest_framework.views import APIView

for studio_pattern in urlpatterns:

    studio_callback = getattr(
        studio_pattern, "callback", None
    )

    studio_class = getattr(
        studio_callback, "cls", None
    )

    if (
        studio_class
        and issubclass(studio_class, APIView)
        and studio_class.__module__.startswith(
            "media_studio."
        )
        and studio_class.__name__ not in (
            "PublishedTextbookDownload",
            "MediaStreamView",
        )
    ):

        existing = list(
            studio_class.authentication_classes
        )

        if StudioSessionAuthentication not in existing:

            studio_class.authentication_classes = [
                StudioSessionAuthentication,
                *existing,
            ]

urlpatterns += [
    path("auth/csrf/", StudioCSRFView.as_view()),
    path("auth/login/", StudioLoginView.as_view()),
    path("auth/session/", StudioSessionView.as_view()),
    path("auth/logout/", StudioLogoutView.as_view()),
]


# MEDIA_MANAGEMENT_V1
from media_studio.api.management import MediaManagementView

urlpatterns += [
    path("management/", MediaManagementView.as_view()),
]


# MEDIA_TRASH_API_V1
from media_studio.api.media_trash import MediaTrashView

urlpatterns += [
    path("trash/", MediaTrashView.as_view()),
]


# RESUMABLE_MEDIA_UPLOAD_V2
from media_studio.api.resumable_uploads import ResumableUploadView

urlpatterns += [
    path(
        "assets/resumable/<uuid:upload_id>/",
        ResumableUploadView.as_view(),
    ),
]

# FTA_LESSON_FACTORY_WORKSPACE_V1
from media_studio.api import lesson_factory as factory_workspace
urlpatterns += [
    path("academy/factory/", factory_workspace.FactoryCatalog.as_view()),
    path("academy/factory/projects/<uuid:project_id>/", factory_workspace.FactoryProject.as_view()),
    path("academy/factory/projects/<uuid:project_id>/generate/", factory_workspace.FactoryGenerate.as_view()),
    path("academy/factory/jobs/<uuid:job_id>/", factory_workspace.FactoryJob.as_view()),
    path("academy/factory/assets/<uuid:asset_id>/review/", factory_workspace.FactoryReview.as_view()),
    path("academy/factory/assets/<uuid:asset_id>/video/", factory_workspace.FactoryVideo.as_view()),
    path("academy/factory/assets/<uuid:asset_id>/pdf/", factory_workspace.FactoryPDF.as_view()),
    path("academy/factory/assets/<uuid:asset_id>/image/<int:index>/", factory_workspace.FactoryImage.as_view()),
    path("academy/factory/assets/<uuid:asset_id>/publication-check/", factory_workspace.FactoryPublicationCheck.as_view()),
]

# FTA_FACTORY_PUBLISH_API_V1
urlpatterns += [
    path("academy/factory/assets/<uuid:asset_id>/publish/", factory_workspace.FactoryPublish.as_view()),
]
