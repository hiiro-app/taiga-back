# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

from django.conf import settings


class Site:
    def __init__(self, domain, scheme, name):
        self.domain = domain
        self.scheme = scheme
        self.name = name


def get_current():
    data = settings.SITES[settings.SITE_ID]
    return Site(**data)


def get_by_id(site_id):
    data = settings.SITES[site_id]
    return Site(**data)
