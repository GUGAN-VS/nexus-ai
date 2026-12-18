"""The shape of the settings in requests and responses (SET-01)."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel

from app.modules.settings.service import check_max_upload_mb

# A limit outside 1 to 50 MB gets a 422 with the reason under max_upload_mb
MaxUploadMb = Annotated[int, AfterValidator(check_max_upload_mb)]


class AppSettingsDetails(BaseModel):
    # The largest file anyone can upload, in MB
    max_upload_mb: int


class AppSettingsUpdate(BaseModel):
    """Only the fields sent are changed (PATCH). More settings can be added here later."""

    max_upload_mb: MaxUploadMb | None = None
