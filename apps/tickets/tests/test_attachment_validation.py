import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile

from apps.tickets.models import validate_attachment_file


def uploaded(name, content):
    return SimpleUploadedFile(name, content)


def test_attachment_validator_accepts_utf8_text_and_supported_signatures():
    validate_attachment_file(uploaded("notes.txt", "Bằng chứng".encode("utf-8")))
    validate_attachment_file(uploaded("document.pdf", b"%PDF-1.7 content"))
    validate_attachment_file(uploaded("photo.png", b"\x89PNG\r\n\x1a\ncontent"))
    validate_attachment_file(uploaded("photo.jpg", b"\xff\xd8\xffcontent"))


@pytest.mark.parametrize(
    ("name", "content", "message"),
    [
        ("payload.exe", b"no", "Chỉ chấp nhận"),
        ("wrong.pdf", b"not a pdf", "không khớp"),
        ("binary.txt", b"bad\x00text", "không được chứa dữ liệu nhị phân"),
        ("invalid.txt", b"\xff", "UTF-8"),
    ],
)
def test_attachment_validator_rejects_invalid_formats(name, content, message):
    with pytest.raises(ValidationError, match=message):
        validate_attachment_file(uploaded(name, content))


def test_attachment_validator_rejects_oversized_file():
    with pytest.raises(ValidationError, match="5 MB"):
        validate_attachment_file(uploaded("large.txt", b"x" * (5 * 1024 * 1024 + 1)))
