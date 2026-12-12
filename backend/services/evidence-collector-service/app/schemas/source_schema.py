from pydantic import BaseModel, ValidationInfo, field_validator
from vora_shared.validators import validate_text_input


class SourceConfigRequest(BaseModel):
    control_name: str
    dp_name: str
    organization_name: str
    source_type: str
    source_name: str | None = None
    config_json: dict

    @field_validator("source_type", "source_name")
    @classmethod
    def _source_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        label = "Source type" if info.field_name == "source_type" else "Source"
        return validate_text_input(value, label)


class DeploymentPointModel(BaseModel):
    id: str
    name: str
    status: str
    path: str
    weightage: int
    remark: str | None = ""

    @field_validator("name", "path", "remark")
    @classmethod
    def _text_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        labels = {"name": "Deployment point", "path": "Path", "remark": "Remark"}
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Field name is unavailable")
        return validate_text_input(value, labels[field_name])


class ControlModel(BaseModel):
    id: str
    name: str
    description: str | None = ""
    deployment_points: list[DeploymentPointModel] = []

    @field_validator("name", "description")
    @classmethod
    def _text_fields(cls, value: str | None, info: ValidationInfo) -> str | None:
        labels = {"name": "Control name", "description": "Control description"}
        field_name = info.field_name
        if field_name is None:
            raise ValueError("Field name is unavailable")
        return validate_text_input(value, labels[field_name])


class SectionModel(BaseModel):
    id: str
    name: str
    controls: list[ControlModel] = []

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        validate_text_input(value, "Section name")
        return value


class SectionsConfigRequest(BaseModel):
    sections: list[SectionModel]


# ---------- combined ----------


class FullConfigRequest(BaseModel):
    source_config: SourceConfigRequest
    sections_config: SectionsConfigRequest
