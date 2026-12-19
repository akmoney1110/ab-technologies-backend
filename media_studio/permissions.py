from rest_framework.permissions import BasePermission


class IsMediaStudioAdministrator(BasePermission):

    message = "You do not have access to AB Tech Media Studio."

    def has_permission(self, request, view):
        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_staff or user.is_superuser)
        )

    def has_object_permission(self, request, view, obj):
        return (
            getattr(obj, "owner_id", None)
            == request.user.pk
        )
