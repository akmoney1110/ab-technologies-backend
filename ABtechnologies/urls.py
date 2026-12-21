"""
URL configuration for ABtechnologies project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import path
from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.conf.urls.static import static

urlpatterns = [
    path("admin/", admin.site.urls),
    
    path("api/ai/", include("ai.urls")),
    path(

        "api/proposals/",

        include("proposals.urls"),

    ),
    path(

        "api/procurement/",

        include("procurement.urls"),

    ),
    path(
        "api/auth/",
        include("authentication.urls"),
    ),
    path(
        "api/projects/",
        include("projects.urls"),
    ),
    path("api/learning/", include("learning.urls")),
    path(
    "api/payments/",
    include("payments.urls"),
),
]
if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )


# FTA_FINANCE_URLS_V1
from django.urls import path, include

urlpatterns += [
    path(
        "api/academy-finance/",
        include("academy_finance.urls")
    ),
]


# AB_MEDIA_STUDIO_URLS_V1
urlpatterns += [
    path("api/media/", include("media_studio.urls")),
]

# BEGIN FTA_FACTORY_INTEGRATION_V2
from learning.services.factory_integration import register as _fta_register_delivery
urlpatterns = _fta_register_delivery(urlpatterns)
# END FTA_FACTORY_INTEGRATION_V2
