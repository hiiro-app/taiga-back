# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import css_inline

from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string


class TemplateMail:
    """
    Renders and sends a single transactional email from Jinja2 templates.

    Template naming convention (same as djmail):
        emails/<name>-subject.jinja
        emails/<name>-body-html.jinja   (optional)
        emails/<name>-body-text.jinja   (optional)
    """

    def __init__(self, name=None):
        # name can be set either via __init__ arg or as a class attribute
        # (djmail's InlineCSSTemplateMail pattern: type("X", (InlineCSSTemplateMail,), {"name": "y"})())
        if name is not None:
            self.name = name

    def _render(self, template_name, context):
        try:
            return render_to_string(template_name, context).strip()
        except Exception:
            return None

    def _build_message(self, to, context, headers=None):
        subject = self._render(f"emails/{self.name}-subject.jinja", context) or ""
        text_body = self._render(f"emails/{self.name}-body-text.jinja", context)
        html_body = self._render(f"emails/{self.name}-body-html.jinja", context)

        if html_body:
            html_body = css_inline.inline(html_body)

        # Normalise recipient to a list
        if isinstance(to, str):
            to_list = [to]
        elif hasattr(to, "email"):
            to_list = [to.email]
        else:
            to_list = list(to)

        msg = EmailMultiAlternatives(
            subject=subject,
            body=text_body or "",
            to=to_list,
            headers=headers or {},
        )
        if html_body:
            msg.attach_alternative(html_body, "text/html")

        return msg

    def __call__(self, to, context, headers=None):
        return self._build_message(to, context, headers=headers)

    def send(self, to, context, headers=None):
        msg = self._build_message(to, context, headers=headers)
        msg.send()
        return msg


class _TemplateProxy:
    """
    Lazy proxy returned by MagicMailBuilder attribute access.
    Calling it returns a TemplateMail message ready for .send().
    """

    def __init__(self, name):
        self._mail = TemplateMail(name)

    def __call__(self, to, context):
        return self._mail(to, context)

    def send(self, to, context):
        return self._mail.send(to, context)


class MagicMailBuilder:
    """
    Drop-in replacement for djmail.template_mail.MagicMailBuilder.

    Usage (unchanged from djmail):
        email = mail_builder.registered_user(user, ctx)
        email.send()

        template = mail_builder.transfer_request
        email = template(user, ctx)
        email.send()
    """

    def __getattr__(self, name):
        return _TemplateProxy(name)


mail_builder = MagicMailBuilder()

# Backwards-compatible alias: replaces djmail's InlineCSSTemplateMail.
# Usage pattern: type("InlineCSSTemplateMail", (InlineCSSTemplateMail,), {"name": name})()
# is equivalent to TemplateMail(name).
InlineCSSTemplateMail = TemplateMail
