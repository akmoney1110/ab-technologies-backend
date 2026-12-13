"""First Tech Academy — institutional tuition management."""

from django.apps import apps
from django.shortcuts import get_object_or_404

from rest_framework.response import Response

from .director_records_api import DirectorRecordsBase


Course = apps.get_model("learning", "Course")

Policy = apps.get_model(
    "learning", "ProfessionalAdmissionPolicy"
)

Price = apps.get_model(
    "learning", "ProfessionalPrice"
)

Exam = apps.get_model(
    "learning", "ProfessionalEntranceExam"
)


REGIONS = {
    "NIGERIA": "NGN",
    "AFRICA": "USD",
    "GLOBAL": "USD",
}


def price_record(price):

    return {
        "id": price.pk,
        "region": price.region,
        "currency": price.currency,
        "amount": str(price.amount),
        "is_active": price.is_active,
    }


def professional_pricing(course):

    policy = Policy.objects.filter(
        course=course
    ).first()

    prices = list(
        Price.objects.filter(
            policy=policy
        ).order_by("region", "pk")
    ) if policy else []

    regions = []

    for region, currency in REGIONS.items():

        records = [
            price for price in prices
            if price.region == region
        ]

        active = [
            price for price in records
            if price.is_active
        ]

        valid = (
            len(active) == 1
            and active[0].currency == currency
            and active[0].amount > 0
        )

        regions.append({
            "region": region,
            "required_currency": currency,
            "configured": valid,
            "active_count": len(active),
            "active_price": (
                price_record(active[0])
                if len(active) == 1
                else None
            ),
            "records": [
                price_record(price)
                for price in records
            ],
        })

    return {
        "course_id": course.pk,
        "title": course.title,
        "department": course.category.name,
        "status": course.status,
        "course_type": course.course_type,
        "policy_id": policy.pk if policy else None,
        "admissions_open": (
            policy.is_open if policy else False
        ),
        "regions": regions,
        "configured_regions": sum(
            region["configured"]
            for region in regions
        ),
        "pricing_ready": all(
            region["configured"]
            for region in regions
        ),
        "published_entrance_exams": (
            Exam.objects.filter(
                policy=policy,
                is_published=True,
            ).count()
            if policy else 0
        ),
    }


class DirectorProfessionalPricing(
    DirectorRecordsBase
):

    def get(self, request):

        courses = Course.objects.select_related(
            "category"
        ).order_by("title", "pk")

        search = request.query_params.get(
            "search", ""
        ).strip()

        if search:
            courses = courses.filter(
                title__icontains=search
            )

        records = [
            professional_pricing(course)
            for course in courses
        ]

        return Response({
            "summary": {
                "courses": len(records),
                "required_regional_prices": (
                    len(records) * 3
                ),
                "configured_regional_prices": sum(
                    item["configured_regions"]
                    for item in records
                ),
                "pricing_ready_courses": sum(
                    item["pricing_ready"]
                    for item in records
                ),
            },
            "results": records,
        })


class DirectorProfessionalPriceDetail(
    DirectorRecordsBase
):

    def get(self, request, course_id):

        course = get_object_or_404(
            Course.objects.select_related("category"),
            pk=course_id,
        )

        return Response(
            professional_pricing(course)
        )
