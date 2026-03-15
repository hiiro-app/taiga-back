# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import logging

from .choices import PLATFORM_SLUG_MAP
from .models import VcsEvent

logger = logging.getLogger(__name__)


def create_vcs_event(project, platform_slug, event_type, item_ref, item_type,
                     data, vcs_user_name=None, vcs_user_url=None, user=None):
    platform = PLATFORM_SLUG_MAP.get(platform_slug)
    if platform is None:
        logger.warning("Unknown VCS platform slug: %s", platform_slug)
        return None

    try:
        return VcsEvent.objects.create(
            project=project,
            event_type=event_type,
            platform=platform,
            item_ref=item_ref,
            item_type=item_type,
            data=data,
            vcs_user_name=vcs_user_name,
            vcs_user_url=vcs_user_url,
            user=user,
        )
    except Exception:
        logger.exception("Failed to create VcsEvent for ref %s", item_ref)
        return None
