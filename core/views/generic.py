
from django.db import transaction
from rest_framework import serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from ..mixins import UserFilterMixin, SoftDeleteMixin, TimestampMixin
from ..serializers import StrictSerializer, validate_empty_input


class BulkDeleteSerializer(StrictSerializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        required=False,
    )


class StrictModelViewSet(viewsets.ModelViewSet):
    """Model viewset that rejects unexpected bodies on delete requests."""

    def destroy(self, request, *args, **kwargs):
        validate_empty_input(request.data)
        return super().destroy(request, *args, **kwargs)


class UserScopedViewSet(UserFilterMixin, TimestampMixin, StrictModelViewSet):
    """
    ViewSet that automatically filters by user and handles timestamps.
    
    Perfect for user-owned resources like tasks, goals, categories.
    
    Usage:
        class TaskViewSet(UserScopedViewSet):
            queryset = Task.objects.all()
            serializer_class = TaskSerializer
            permission_classes = [IsAuthenticated]
    """

    pass


class SoftDeleteViewSet(SoftDeleteMixin, UserFilterMixin, StrictModelViewSet):
    """
    ViewSet with soft delete capability.
    
    Requires model to have 'is_deleted' BooleanField.
    
    Usage:
        class MyViewSet(SoftDeleteViewSet):
            queryset = MyModel.objects.all()
            serializer_class = MySerializer
    """

    pass


class BulkOperationsViewSet(UserFilterMixin, StrictModelViewSet):
    """
    ViewSet with bulk create, update, and delete operations.
    
    Adds three custom actions:
    - bulk_create: Create multiple instances at once
    - bulk_update: Update multiple instances at once
    - bulk_delete: Delete multiple instances at once
    """

    @action(detail=False, methods=["post"], url_path="bulk-create")
    def bulk_create(self, request):
        """
        Create multiple instances at once.
        
        Expects a list of objects in the request body.
        
        Example:
            POST /api/tasks/bulk-create/
            [
                {"title": "Task 1", "priority": 1},
                {"title": "Task 2", "priority": 2}
            ]
        """
        serializer = self.get_serializer(data=request.data, many=True)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["patch"], url_path="bulk-update")
    def bulk_update(self, request):
        """
        Update multiple instances at once.
        
        Expects a list of objects with 'id' field in the request body.
        
        Example:
            PATCH /api/tasks/bulk-update/
            [
                {"id": 1, "is_completed": true},
                {"id": 2, "is_completed": true}
            ]
        """
        if not isinstance(request.data, list):
            raise ValidationError({"detail": "Expected a list of items."})

        validated_items = []
        for item_data in request.data:
            if not isinstance(item_data, dict):
                raise ValidationError({"detail": "Each item must be an object."})

            item_id = item_data.get("id")
            if (
                isinstance(item_id, bool)
                or not isinstance(item_id, int)
                or item_id < 1
            ):
                raise ValidationError(
                    {"detail": "Each item must include a positive integer 'id'."}
                )
            validated_items.append((item_data, item_id))

        updated_items = []
        with transaction.atomic():
            for item_data, item_id in validated_items:
                instance = self.get_queryset().filter(id=item_id).first()
                if not instance:
                    continue

                self.check_object_permissions(request, instance)

                serializer = self.get_serializer(
                    instance, data=item_data, partial=True
                )
                serializer.is_valid(raise_exception=True)
                serializer.save()
                updated_items.append(serializer.data)

        return Response(updated_items, status=status.HTTP_200_OK)

    @action(detail=False, methods=["delete"], url_path="bulk-delete")
    def bulk_delete(self, request):
        """
        Delete multiple instances at once.
        
        Expects a list of IDs in the request body.
        
        Example:
            DELETE /api/tasks/bulk-delete/
            {"ids": [1, 2, 3, 4, 5]}
        """
        serializer = BulkDeleteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {
                    "detail": "Expected 'ids' to be a list of positive integers.",
                    "errors": serializer.errors,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        ids = serializer.validated_data.get("ids", [])
        queryset = self.get_queryset().filter(id__in=ids)
        for instance in queryset:
            self.check_object_permissions(request, instance)

        count = queryset.count()
        queryset.delete()

        return Response(
            {"detail": f"Successfully deleted {count} items."},
            status=status.HTTP_204_NO_CONTENT,
        )
