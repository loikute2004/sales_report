from pathlib import PurePosixPath

from django.http import FileResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.generics import GenericAPIView
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.models import User
from apps.tickets.models import Attachment, Category, Comment, Ticket

from .filters import TicketFilter
from .permissions import TicketRolePermission
from .serializers import (
    AssignTicketSerializer,
    AttachmentReadSerializer,
    AttachmentUploadSerializer,
    CategorySerializer,
    CommentSerializer,
    StaffTicketWriteSerializer,
    TicketReadSerializer,
    TicketWriteSerializer,
)
from .services import (
    assign_ticket,
    close_ticket,
    get_visible_tickets,
    update_ticket_from_api,
)


class LoginRateThrottle(ScopedRateThrottle):
    scope = "login"


class LoginTokenView(TokenObtainPairView):
    throttle_classes = [LoginRateThrottle]
    serializer_class = TokenObtainPairSerializer

    def get_permissions(self) -> list[BasePermission]:
        return [AllowAny()]


class RefreshTokenView(TokenRefreshView):
    throttle_classes = [LoginRateThrottle]

    def get_permissions(self) -> list[BasePermission]:
        return [AllowAny()]


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request={
            "application/json": {
                "type": "object",
                "properties": {"refresh": {"type": "string"}},
                "required": ["refresh"],
            }
        },
        responses={204: None, 400: {"type": "object"}},
        description="Thu hồi refresh token của chính người dùng hiện tại.",
    )
    def post(self, request):
        raw_token = request.data.get("refresh")
        if not isinstance(raw_token, str) or not raw_token:
            raise ValidationError({"refresh": "Trường refresh là bắt buộc."})

        try:
            token = RefreshToken(raw_token)  # type: ignore[arg-type]
        except TokenError as error:
            raise ValidationError({"refresh": "Refresh token không hợp lệ."}) from error

        if str(token.get("user_id")) != str(request.user.pk):
            raise ValidationError(
                {"refresh": "Chỉ có thể thu hồi token của tài khoản hiện tại."}
            )
        token.blacklist()
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    list=extend_schema(summary="Danh sách ticket", tags=["Tickets"]),
    create=extend_schema(
        request=TicketWriteSerializer,
        responses={201: TicketReadSerializer},
        summary="Tạo ticket",
        tags=["Tickets"],
    ),
    retrieve=extend_schema(summary="Chi tiết ticket", tags=["Tickets"]),
    partial_update=extend_schema(
        request=StaffTicketWriteSerializer,
        responses={200: TicketReadSerializer},
        summary="Cập nhật ticket",
        tags=["Tickets"],
    ),
    update=extend_schema(
        request=StaffTicketWriteSerializer,
        responses={200: TicketReadSerializer},
        summary="Cập nhật ticket",
        tags=["Tickets"],
    ),
    destroy=extend_schema(summary="Xóa ticket", tags=["Tickets"]),
)
class TicketViewSet(viewsets.ModelViewSet):
    queryset = Ticket.objects.none()
    permission_classes = [TicketRolePermission]
    filterset_class = TicketFilter
    search_fields = ["title", "description"]
    ordering_fields = ["created_at", "updated_at", "priority", "status"]
    ordering = ["-created_at"]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset
        queryset = get_visible_tickets(self.request.user)
        if (
            self.action in {"update", "partial_update", "destroy"}
            and self.request.user.role == User.Role.CUSTOMER
        ):
            queryset = queryset.filter(status=Ticket.Status.NEW)
        return queryset

    def get_serializer_class(self):
        if self.action in {"list", "retrieve"}:
            return TicketReadSerializer
        if self.action == "assign":
            return AssignTicketSerializer
        if getattr(self, "swagger_fake_view", False):
            if self.action in {"update", "partial_update"}:
                return StaffTicketWriteSerializer
            return TicketWriteSerializer
        if (
            self.action in {"update", "partial_update"}
            and self.request.user.role == User.Role.MANAGER
        ):
            return StaffTicketWriteSerializer
        return TicketWriteSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        response_data = TicketReadSerializer(
            serializer.instance,
            context=self.get_serializer_context(),
        ).data
        return Response(
            response_data,
            status=status.HTTP_201_CREATED,
            headers=self.get_success_headers(response_data),
        )

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        serializer.instance = update_ticket_from_api(
            serializer.instance.pk,
            serializer.validated_data,
        )

    @extend_schema(
        request=AssignTicketSerializer,
        responses={200: TicketReadSerializer, 400: None, 403: None, 409: None},
        summary="Phân công ticket cho agent",
        tags=["Tickets"],
    )
    @action(detail=True, methods=["post"])
    def assign(self, request, *args, **kwargs):
        ticket = self.get_object()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        ticket = assign_ticket(ticket.pk, serializer.validated_data["assignee"])
        return Response(TicketReadSerializer(ticket).data)

    @extend_schema(
        request=None,
        responses={200: TicketReadSerializer, 403: None, 409: None},
        summary="Đóng ticket",
        tags=["Tickets"],
    )
    @action(detail=True, methods=["post"])
    def close(self, request, *args, **kwargs):
        ticket = self.get_object()
        ticket = close_ticket(ticket.pk)
        return Response(TicketReadSerializer(ticket).data)


class CategoryViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


def get_ticket_for_user(ticket_pk, user):
    return get_object_or_404(get_visible_tickets(user), pk=ticket_pk)


class TicketCommentsView(GenericAPIView):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return Comment.objects.select_related("author", "ticket").filter(
            ticket__in=get_visible_tickets(self.request.user)
        )

    def get_ticket(self):
        return get_ticket_for_user(self.kwargs["ticket_pk"], self.request.user)

    @extend_schema(summary="Danh sách bình luận của ticket", tags=["Comments"])
    def get(self, request, ticket_pk):
        ticket = self.get_ticket()
        comments = self.get_queryset().filter(ticket=ticket)
        return Response(self.get_serializer(comments, many=True).data)

    @extend_schema(summary="Thêm bình luận vào ticket", tags=["Comments"])
    def post(self, request, ticket_pk):
        ticket = self.get_ticket()
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = serializer.save(ticket=ticket, author=request.user)
        return Response(
            self.get_serializer(comment).data,
            status=status.HTTP_201_CREATED,
        )


class TicketAttachmentsView(GenericAPIView):
    serializer_class = AttachmentReadSerializer
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_queryset(self):
        return Attachment.objects.select_related("uploaded_by", "ticket").filter(
            ticket__in=get_visible_tickets(self.request.user)
        )

    def get_ticket(self):
        return get_ticket_for_user(self.kwargs["ticket_pk"], self.request.user)

    @extend_schema(summary="Danh sách tệp đính kèm của ticket", tags=["Attachments"])
    def get(self, request, ticket_pk):
        ticket = self.get_ticket()
        attachments = self.get_queryset().filter(ticket=ticket)
        serializer = AttachmentReadSerializer(
            attachments,
            many=True,
            context=self.get_serializer_context(),
        )
        return Response(serializer.data)

    @extend_schema(
        request=AttachmentUploadSerializer,
        responses={201: AttachmentReadSerializer, 400: None},
        summary="Tải tệp đính kèm lên",
        tags=["Attachments"],
    )
    def post(self, request, ticket_pk):
        ticket = self.get_ticket()
        serializer = AttachmentUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        attachment = serializer.save(ticket=ticket, uploaded_by=request.user)
        output = AttachmentReadSerializer(
            attachment,
            context=self.get_serializer_context(),
        )
        return Response(output.data, status=status.HTTP_201_CREATED)


class AttachmentDownloadView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        responses={(200, "application/octet-stream"): bytes, 404: None},
        summary="Tải tệp đính kèm",
        tags=["Attachments"],
    )
    def get(self, request, ticket_pk, pk):
        ticket = get_ticket_for_user(ticket_pk, request.user)
        attachment = get_object_or_404(
            Attachment.objects.filter(ticket=ticket),
            pk=pk,
        )
        filename = PurePosixPath(attachment.original_filename.replace("\\", "/")).name
        response = FileResponse(
            attachment.file.open("rb"),
            as_attachment=True,
            filename=filename,
            content_type=attachment.content_type,
        )
        response["X-Content-Type-Options"] = "nosniff"
        return response
