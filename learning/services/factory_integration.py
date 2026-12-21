"""Factory-only signed delivery integration. Existing lesson authorization is reused."""
import hmac
from pathlib import Path
from django.conf import settings
from django.db import transaction
from django.http import HttpResponse, Http404
from django.urls import path, resolve, URLResolver, Resolver404
from django.urls.resolvers import RegexPattern
from django.views.decorators.http import require_safe
from rest_framework.test import APIRequestFactory, force_authenticate

HOST = "firsttechacademy.abtechbridge.com"
HEALTH = "/api/learning/factory-delivery-check/"


def lesson_path(programme, lesson_id, enrollment_id=1):
    if programme == "academic":
        return f"/api/learning/student/lessons/{int(lesson_id)}/"
    if programme == "professional":
        return f"/api/learning/professional/learning/enrollments/{int(enrollment_id)}/lessons/{int(lesson_id)}/"
    raise ValueError("Unknown programme")


def positive(value):
    if isinstance(value, bool):
        raise ValueError("Invalid id")
    value = int(value)
    if value < 1:
        raise ValueError("Invalid id")
    return value


def delivery_context(data, programme, kwargs):
    if programme == "academic":
        return {"enrollment_id": positive(data["enrollment"]["id"]),
                "form_cycle_id": positive(data["form_cycle"]["id"])}
    return {"enrollment_id": positive(kwargs["enrollment_id"])}


def authorize_redemption(user, ticket):
    # This call is internal-only: a valid signed ticket is the credential.
    # The original view still applies its current object/term/enrollment permissions.
    try:
        programme = ticket["p"]
        context = ticket["c"]
        enrollment = positive(context["enrollment_id"])
        lesson_id = positive(ticket["l"])
        query = ({"enrollment_id": enrollment,
                  "form_cycle_id": positive(context["form_cycle_id"])}
                 if programme == "academic" else {})
        url = lesson_path(programme, lesson_id, enrollment)
        match = resolve(url)
        if not getattr(match.func, "_fta_factory_delivery", False):
            return False
        req = APIRequestFactory().get(url, query, secure=True, HTTP_HOST=HOST)
        req.resolver_match = match
        req._fta_factory_rechecking = True
        force_authenticate(req, user=user)
        with transaction.atomic():
            response = match.func(req, **match.kwargs)
            authorized = response.status_code == 200
            # The academic GET may initialize a progress row. Redemption must not do so.
            transaction.set_rollback(True)
        return authorized
    except (KeyError, TypeError, ValueError, Http404, Resolver404):
        return False


@require_safe
def delivery_health(request):
    try:
        secret = (Path(settings.ACADEMY_PRIVATE_RESOURCE_ROOT) / ".factory-delivery-probe").read_text().strip()
        supplied = request.headers.get("X-FTA-Delivery-Probe", "")
        if not secret or not hmac.compare_digest(secret, supplied):
            raise Http404
        programme = request.GET.get("programme", "")
        lesson_id = positive(request.GET.get("lesson_id"))
        match = resolve(lesson_path(programme, lesson_id))
        if not getattr(match.func, "_fta_factory_delivery", False):
            raise Http404
        route = resolve(f"/api/learning/factory-media/{programme}/{lesson_id}/section/1/")
        if route.url_name != "fta-factory-media":
            raise Http404
    except (OSError, ValueError, TypeError, Resolver404):
        raise Http404
    response = HttpResponse(status=204)
    response["Cache-Control"] = "no-store"
    return response


def register(patterns):
    from learning.services.factory_delivery import factory_media, wrap_lesson_view
    # Resolve the original routes without re-importing the URL module being initialized.
    original = URLResolver(RegexPattern(r"^/"), list(patterns))
    academic = original.resolve(lesson_path("academic", 1))
    professional = original.resolve(lesson_path("professional", 1, 1))
    if academic.kwargs != {"lesson_id": 1} or professional.kwargs != {"enrollment_id": 1, "lesson_id": 1}:
        raise RuntimeError("Unexpected student route signature")
    return [
        path("api/learning/factory-media/<str:programme>/<int:lesson_id>/<str:kind>/<int:entry_id>/", factory_media, name="fta-factory-media"),
        path("api/learning/factory-delivery-check/", delivery_health, name="fta-factory-delivery-check"),
        path("api/learning/student/lessons/<int:lesson_id>/", wrap_lesson_view(academic.func, "academic"), name=academic.url_name),
        path("api/learning/professional/learning/enrollments/<int:enrollment_id>/lessons/<int:lesson_id>/", wrap_lesson_view(professional.func, "professional"), name=professional.url_name),
    ] + list(patterns)
