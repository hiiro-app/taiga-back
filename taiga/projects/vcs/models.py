# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from django.conf import settings
from django.db import models
from django.utils import timezone

from taiga.base.db.models.fields import JSONField

from .choices import VcsEventType, VcsPlatform


class VcsEvent(models.Model):
    project = models.ForeignKey(
        "projects.Project",
        on_delete=models.CASCADE,
        related_name="vcs_events",
    )
    created_at = models.DateTimeField(default=timezone.now, db_index=True)

    event_type = models.SmallIntegerField(choices=VcsEventType.choices)
    platform = models.SmallIntegerField(choices=VcsPlatform.choices)

    # Reference to the Taiga item (ref number within the project)
    item_ref = models.IntegerField(db_index=True)

    # Content type label for the referenced item, e.g. "userstories.userstory"
    item_type = models.CharField(max_length=255)

    # Structured data depending on event_type:
    #   commit: {commit_id, commit_url, commit_message, commit_short_message}
    #   branch: {branch_name, branch_url}
    #   pull_request: {pr_number, pr_url, pr_title, pr_state}
    #   pipeline: {pipeline_id, pipeline_url, pipeline_status}
    data = JSONField(default=dict)

    # VCS-side user info (always stored for display)
    vcs_user_name = models.CharField(max_length=255, null=True, blank=True)
    vcs_user_url = models.CharField(max_length=500, null=True, blank=True)

    # Mapped Taiga user (if resolved via AuthData)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="vcs_events",
    )

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["project", "item_ref"]),
            models.Index(fields=["project", "event_type"]),
        ]
