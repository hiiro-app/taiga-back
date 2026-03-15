# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from django.db.models import IntegerChoices
from django.utils.translation import gettext_lazy as _


class VcsEventType(IntegerChoices):
    commit = 1, _("Commit")
    branch = 2, _("Branch")
    pull_request = 3, _("Pull Request")
    pipeline = 4, _("Pipeline")


class VcsPlatform(IntegerChoices):
    github = 1, _("GitHub")
    gitlab = 2, _("GitLab")
    bitbucket = 3, _("BitBucket")
    gogs = 4, _("Gogs")


PLATFORM_SLUG_MAP = {
    "github": VcsPlatform.github,
    "gitlab": VcsPlatform.gitlab,
    "bitbucket": VcsPlatform.bitbucket,
    "gogs": VcsPlatform.gogs,
}
