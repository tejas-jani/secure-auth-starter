"""Renders the emails in app/templates/email with Jinja2.

Each email has an HTML version (`<name>.html`, extending base.html) and a plain-text version
(`<name>.txt`) for clients that don't show HTML. HTML templates are auto-escaped, so a user's
name can't inject markup.
"""

from jinja2 import Environment, PackageLoader, StrictUndefined, select_autoescape

from app.core.config import get_settings
from app.services.email_service import EmailMessage

_environment = Environment(
    loader=PackageLoader("app", "templates/email"),
    autoescape=select_autoescape(["html"]),
    undefined=StrictUndefined,  # a missing variable is an error, not an empty string
    keep_trailing_newline=True,
)


def render_email(template: str, *, to: str, subject: str, **context: object) -> EmailMessage:
    values = {"app_name": get_settings().app_name, "subject": subject, **context}
    return EmailMessage(
        to=to,
        subject=subject,
        text=_environment.get_template(f"{template}.txt").render(values),
        html=_environment.get_template(f"{template}.html").render(values),
    )
