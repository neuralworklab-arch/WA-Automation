"""Reusable local & Meta template management."""

from __future__ import annotations

from src.core.exceptions import ValidationError
from src.core.models import MetaTemplate
from src.db.models import MessageTemplateORM
from src.db.repository import Repository
from src.messaging.links import validate_whatsapp_link


class TemplateService:
    """CRUD wrapper over stored message templates."""

    def __init__(self, repo: Repository) -> None:
        self.repo = repo

    def save_local_template(
        self,
        *,
        name: str,
        body: str,
        category: str = "utility",
        default_values: dict[str, str] | None = None,
        link_url: str | None = None,
    ) -> MessageTemplateORM:
        clean_name = name.strip()
        clean_body = body.strip()
        if not clean_name:
            raise ValidationError("Template name is required.")
        if not clean_body:
            raise ValidationError("Template body cannot be empty.")
        clean_link = (link_url or "").strip() or None
        if clean_link:
            link_res = validate_whatsapp_link(clean_link)
            if not link_res.is_valid_format:
                raise ValidationError(f"Invalid WhatsApp link: {link_res.reason}")
        return self.repo.save_template(
            name=clean_name,
            body=clean_body,
            category=category,
            source="local",
            default_values=default_values or {},
            link_url=clean_link,
        )

    def sync_meta_templates(self, templates: list[MetaTemplate]) -> int:
        count = 0
        for tpl in templates:
            self.repo.save_template(
                name=f"meta:{tpl.name} ({tpl.language})",
                body=tpl.body_text,
                category=tpl.category.lower(),
                source="meta",
                meta_template_name=tpl.name,
                meta_language=tpl.language,
                meta_status=tpl.status,
                meta_components=tpl.components,
            )
            count += 1
        return count

    def list_templates(self, source: str | None = None) -> list[MessageTemplateORM]:
        return self.repo.list_templates(source=source)

    def delete_template(self, template_id: int) -> bool:
        return self.repo.delete_template(template_id)
