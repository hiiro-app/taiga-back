# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from django.contrib.contenttypes.models import ContentType

from taiga.base import response
from taiga.base.api import ReadOnlyListViewSet

from . import permissions
from . import serializers
from .choices import VcsEventType, PLATFORM_SLUG_MAP
from .models import VcsEvent


class VcsEventViewSet(ReadOnlyListViewSet):
    serializer_class = serializers.VcsEventSerializer
    content_type = None

    def get_content_type(self):
        app_name, model = self.content_type.split(".", 1)
        return ContentType.objects.get_by_natural_key(app_name, model)

    def get_queryset(self):
        ct = self.get_content_type()
        model_cls = ct.model_class()
        qs = model_cls.objects.all()
        return self.filter_queryset(qs)

    def list(self, request):
        return response.NotFound()

    def retrieve(self, request, pk):
        obj = self.get_object()
        self.check_permissions(request, "retrieve", obj)

        qs = VcsEvent.objects.filter(
            project=obj.project,
            item_ref=obj.ref,
        )

        event_type = request.GET.get("event_type")
        if event_type:
            try:
                qs = qs.filter(event_type=VcsEventType[event_type])
            except KeyError:
                pass

        platform = request.GET.get("platform")
        if platform:
            platform_enum = PLATFORM_SLUG_MAP.get(platform)
            if platform_enum is not None:
                qs = qs.filter(platform=platform_enum)

        qs = qs.order_by("-created_at").select_related("user")

        page = self.paginate_queryset(qs)
        if page is not None:
            serializer = self.get_pagination_serializer(page)
            return response.Ok(serializer.data)

        serializer = self.get_serializer(qs, many=True)
        return response.Ok(serializer.data)


class EpicVcsEvents(VcsEventViewSet):
    content_type = "epics.epic"
    permission_classes = (permissions.EpicVcsEventPermission,)


class UserStoryVcsEvents(VcsEventViewSet):
    content_type = "userstories.userstory"
    permission_classes = (permissions.UserStoryVcsEventPermission,)


class TaskVcsEvents(VcsEventViewSet):
    content_type = "tasks.task"
    permission_classes = (permissions.TaskVcsEventPermission,)


class IssueVcsEvents(VcsEventViewSet):
    content_type = "issues.issue"
    permission_classes = (permissions.IssueVcsEventPermission,)
