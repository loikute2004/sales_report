from pathlib import PurePosixPath
from typing import Any

from django.urls import reverse
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.accounts.models import User
from apps.tickets.models import Attachment, Category, Comment, Ticket


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name"]
        read_only_fields = fields


class RejectUnknownFieldsMixin(serializers.Serializer):
    def to_internal_value(self, data: Any) -> Any:
        unknown_fields = set(data.keys()) - set(self.fields)
        if unknown_fields:
            raise serializers.ValidationError(
                {
                    field: "Trường này không được hỗ trợ."
                    for field in sorted(unknown_fields)
                }
            )
        return super().to_internal_value(data)


class TicketReadSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    created_by_username = serializers.CharField(
        source="created_by.username",
        read_only=True,
    )
    assignee_username = serializers.CharField(
        source="assignee.username",
        read_only=True,
        allow_null=True,
    )

    class Meta:
        model = Ticket
        fields = [
            "id",
            "title",
            "description",
            "status",
            "priority",
            "category",
            "category_name",
            "created_by",
            "created_by_username",
            "assignee",
            "assignee_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class TicketWriteSerializer(RejectUnknownFieldsMixin, serializers.ModelSerializer):
    category = serializers.PrimaryKeyRelatedField(queryset=Category.objects.all())
    description = serializers.CharField(max_length=10000)

    class Meta:
        model = Ticket
        fields = ["title", "description", "category", "priority"]


class StaffTicketWriteSerializer(TicketWriteSerializer):
    status = serializers.ChoiceField(choices=Ticket.Status.choices, required=False)

    class Meta(TicketWriteSerializer.Meta):
        fields = [*TicketWriteSerializer.Meta.fields, "status"]


class AssignTicketSerializer(RejectUnknownFieldsMixin):
    assignee = serializers.PrimaryKeyRelatedField(
        queryset=User.objects.filter(
            role=User.Role.AGENT,
            is_active=True,
        )
    )


class CommentSerializer(RejectUnknownFieldsMixin, serializers.ModelSerializer):
    content = serializers.CharField(max_length=10000)

    author_username = serializers.CharField(source="author.username", read_only=True)

    class Meta:
        model = Comment
        fields = ["id", "ticket", "author", "author_username", "content", "created_at"]
        read_only_fields = ["id", "ticket", "author", "author_username", "created_at"]


class AttachmentReadSerializer(serializers.ModelSerializer):
    uploaded_by_username = serializers.CharField(
        source="uploaded_by.username",
        read_only=True,
    )
    download_url = serializers.SerializerMethodField()

    class Meta:
        model = Attachment
        fields = [
            "id",
            "ticket",
            "original_filename",
            "content_type",
            "size",
            "uploaded_by",
            "uploaded_by_username",
            "created_at",
            "download_url",
        ]
        read_only_fields = fields

    @extend_schema_field(OpenApiTypes.URI)
    def get_download_url(self, attachment) -> str:
        request = self.context.get("request")
        path = reverse(
            "api:attachment-download",
            kwargs={"ticket_pk": attachment.ticket_id, "pk": attachment.pk},
        )
        return request.build_absolute_uri(path) if request else path


class AttachmentUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Attachment
        fields = ["file"]

    def create(self, validated_data):
        uploaded_file = validated_data["file"]
        filename = PurePosixPath(uploaded_file.name.replace("\\", "/")).name
        extension = PurePosixPath(filename).suffix.lower()
        content_types = {
            ".pdf": "application/pdf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".txt": "text/plain",
        }
        return Attachment.objects.create(
            **validated_data,
            original_filename=filename,
            content_type=content_types[extension],
            size=uploaded_file.size,
        )
