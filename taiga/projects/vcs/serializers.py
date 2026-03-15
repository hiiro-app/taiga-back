# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from taiga.base.api import serializers
from taiga.base.fields import Field, MethodField


class VcsEventSerializer(serializers.LightSerializer):
    id = Field()
    project = Field(attr="project_id")
    created_at = Field()
    event_type = Field()
    platform = Field()
    item_ref = Field()
    item_type = Field()
    data = Field()
    vcs_user_name = Field()
    vcs_user_url = Field()
    user = MethodField()

    def get_user(self, obj):
        if obj.user_id:
            return {
                "id": obj.user_id,
                "username": obj.user.username if obj.user else None,
                "name": obj.user.get_full_name() if obj.user else None,
            }
        return None
