# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import datetime as dt

from jinja2 import Environment
from jinja2.utils import markupsafe

from django.utils.translation import gettext, gettext_lazy as _, ngettext, pgettext

from sr import sr

from taiga.base import sites
from taiga.front.urls import urls


EXTRA_FIELD_VERBOSE_NAMES = {
    "description_diff": _("description"),
    "content_diff": _("content"),
    "blocked_note_diff": _("blocked note"),
    "milestone": _("sprint"),
}


def resolve_front_url(type, *args):
    site = sites.get_by_id("front")
    url_tmpl = "{scheme}//{domain}{url}"
    scheme = site.scheme and "{0}:".format(site.scheme) or ""
    url = urls[type].format(*args)
    return url_tmpl.format(scheme=scheme, domain=site.domain, url=url)


def verbose_name(obj_class, field_name):
    if field_name in EXTRA_FIELD_VERBOSE_NAMES:
        return EXTRA_FIELD_VERBOSE_NAMES[field_name]
    try:
        return obj_class._meta.get_field(field_name).verbose_name
    except Exception:
        return field_name


def lists_diff(list1, list2):
    """
    Get the difference of two list and remove None values.

    >>> list1 = ["a", None, "b", "c"]
    >>> list2 = [None, "b", "d", "e"]
    >>> list(filter(None.__ne__, set(list1) - set(list2)))
    ['c', 'a']
    """
    return list(filter(None.__ne__, set(list1) - set(list2)))


def mdrender(project, text) -> str:
    if text:
        from taiga.mdrender.service import render
        return markupsafe.Markup(render(project, text))
    return ""


def parse_and_format_date(value, *args):
    date_value = dt.datetime.strptime(value, '%Y-%m-%d')
    return date_value.strftime('%d %b %Y')


def environment(**options):
    # Add i18n extension for {% trans %} / {% blocktrans %} tags in Jinja2 templates.
    # django_jinja enabled this automatically; the built-in backend does not.
    extensions = list(options.get("extensions") or [])
    if "jinja2.ext.i18n" not in extensions:
        extensions.append("jinja2.ext.i18n")
    options["extensions"] = extensions

    env = Environment(**options)

    # Wire up Django's translation functions into the i18n extension.
    env.install_gettext_callables(gettext, ngettext, pgettext=pgettext)

    env.globals.update({
        # i18n globals (for {{ _("...") }} syntax in templates)
        "_": gettext,
        "gettext": gettext,
        "ngettext": ngettext,
        "pgettext": pgettext,
        # sr (django-sr string replacement)
        "sr": sr,
        # project-specific globals
        "resolve_front_url": resolve_front_url,
        "verbose_name": verbose_name,
        "lists_diff": lists_diff,
        "mdrender": mdrender,
    })
    env.filters["parse_and_format_date"] = parse_and_format_date
    return env
