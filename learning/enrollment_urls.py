from django.urls import path
from .enrollment_api import Enrollment, FreeActivation
urlpatterns=[path('',Enrollment.as_view()),path('applications/<uuid:reference>/activate-free/',FreeActivation.as_view())]
