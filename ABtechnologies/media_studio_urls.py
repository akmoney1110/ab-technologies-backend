from django.urls import include, path

urlpatterns = [
    path("api/media/", include("media_studio.urls")),
]
