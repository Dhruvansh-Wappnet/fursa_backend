from __future__ import annotations

from django.core.exceptions import ValidationError
from django.template import Context
from django.template import Template
from django.template.loader import render_to_string
from django.utils.safestring import mark_safe


def render_email_template_string(template_string: str, context: dict) -> str:
    """
    Safely renders a Django template string with context.
    """
    try:
        template = Template(template_string)
        rendered = template.render(Context(context))
        return mark_safe(rendered)
    except Exception as e:
        raise ValidationError(f"Failed to render template: {str(e)}")


def render_email_template_with_base(
    content_string: str,
    context: dict,
    base_template: str = "authentication/base.html",
    language: str = "en",
) -> str:
    """
    Renders the dynamic email content inside a base layout template.
    """
    rendered_body = Template(content_string).render(Context(context))
    context_with_wrapper = {
        **context,
        "email_body": mark_safe(rendered_body),
        "language": language,
        "is_rtl": language == "ar",
    }
    return render_to_string(base_template, context_with_wrapper)
