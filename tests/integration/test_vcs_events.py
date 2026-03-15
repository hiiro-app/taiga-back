# -*- coding: utf-8 -*-
# This Source Code Form is subject to the terms of the Mozilla Public
# License, v. 2.0. If a copy of the MPL was not distributed with this
# file, You can obtain one at http://mozilla.org/MPL/2.0/.
#
# Copyright (c) 2021-present Kaleidos INC

import pytest
from copy import deepcopy

from django.urls import reverse
from django.core import mail

from taiga.hooks.gitlab import event_hooks
from taiga.projects.userstories.models import UserStory
from taiga.projects.history.services import take_snapshot
from taiga.projects.vcs.models import VcsEvent
from taiga.projects.vcs.choices import VcsEventType, VcsPlatform
from taiga.projects.vcs.services import create_vcs_event

from .. import factories as f

pytestmark = pytest.mark.django_db


push_base_payload = {
    "object_kind": "push",
    "before": "95790bf891e76fee5e1747ab589903a6a1f80f22",
    "after": "da1560886d4f094c3e6c9ef40349f7d38b5d27d7",
    "ref": "refs/heads/master",
    "checkout_sha": "da1560886d4f094c3e6c9ef40349f7d38b5d27d7",
    "user_id": 4,
    "user_name": "John Smith",
    "user_email": "john@example.com",
    "user_avatar": "https://s.gravatar.com/avatar/d4c74594d841139328695756648b6bd6?s=80",
    "project_id": 15,
    "project": {
        "name": "Diaspora",
        "description": "",
        "web_url": "http://example.com/mike/diaspora",
        "avatar_url": None,
        "git_ssh_url": "git@example.com:mike/diaspora.git",
        "git_http_url": "http://example.com/mike/diaspora.git",
        "namespace": "Mike",
        "visibility_level": 0,
        "path_with_namespace": "mike/diaspora",
        "default_branch": "master",
        "homepage": "http://example.com/mike/diaspora",
        "url": "git@example.com:mike/diaspora.git",
        "ssh_url": "git@example.com:mike/diaspora.git",
        "http_url": "http://example.com/mike/diaspora.git"
    },
    "repository": {
        "name": "Diaspora",
        "url": "git@example.com:mike/diaspora.git",
        "description": "",
        "homepage": "http://example.com/mike/diaspora",
        "git_http_url": "http://example.com/mike/diaspora.git",
        "git_ssh_url": "git@example.com:mike/diaspora.git",
        "visibility_level": 0
    },
    "commits": [],
    "total_commits_count": 0
}


#
# SERVICE TESTS
#

def test_create_vcs_event():
    project = f.ProjectFactory.create()
    event = create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={
            "commit_id": "abc123",
            "commit_url": "http://example.com/commit/abc123",
            "commit_message": "Fix bug TG-1",
            "commit_short_message": "Fix bug TG-1",
        },
        vcs_user_name="John Smith",
        vcs_user_url="http://example.com/john",
    )

    assert event is not None
    assert event.event_type == VcsEventType.commit
    assert event.platform == VcsPlatform.gitlab
    assert event.item_ref == 1
    assert event.item_type == "userstories.userstory"
    assert event.data["commit_id"] == "abc123"
    assert event.vcs_user_name == "John Smith"
    assert event.user is None
    assert VcsEvent.objects.count() == 1


def test_create_vcs_event_with_user():
    project = f.ProjectFactory.create()
    user = f.UserFactory.create()
    event = create_vcs_event(
        project=project,
        platform_slug="github",
        event_type=VcsEventType.pull_request,
        item_ref=5,
        item_type="issues.issue",
        data={"pr_number": 42, "pr_url": "http://example.com/pr/42", "pr_title": "Fix TG-5"},
        user=user,
    )

    assert event is not None
    assert event.platform == VcsPlatform.github
    assert event.event_type == VcsEventType.pull_request
    assert event.user == user


def test_create_vcs_event_unknown_platform():
    project = f.ProjectFactory.create()
    event = create_vcs_event(
        project=project,
        platform_slug="unknown_platform",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={},
    )

    assert event is None
    assert VcsEvent.objects.count() == 0


def test_create_vcs_event_all_platforms():
    project = f.ProjectFactory.create()
    for slug, expected_platform in [("github", VcsPlatform.github),
                                     ("gitlab", VcsPlatform.gitlab),
                                     ("bitbucket", VcsPlatform.bitbucket),
                                     ("gogs", VcsPlatform.gogs)]:
        event = create_vcs_event(
            project=project,
            platform_slug=slug,
            event_type=VcsEventType.commit,
            item_ref=1,
            item_type="userstories.userstory",
            data={},
        )
        assert event.platform == expected_platform


def test_create_vcs_event_all_event_types():
    project = f.ProjectFactory.create()
    for event_type in VcsEventType:
        event = create_vcs_event(
            project=project,
            platform_slug="gitlab",
            event_type=event_type,
            item_ref=1,
            item_type="userstories.userstory",
            data={},
        )
        assert event.event_type == event_type

    assert VcsEvent.objects.count() == len(VcsEventType)


#
# PUSH EVENT HOOK INTEGRATION: VCS EVENTS CREATED ALONGSIDE HISTORY
#

def test_push_event_creates_vcs_event_on_status_change(client):
    creation_status = f.UserStoryStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_us"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.UserStoryStatusFactory(project=creation_status.project)
    user_story = f.UserStoryFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (user_story.ref, new_status.slug),
        "id": "b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327",
        "url": "http://example.com/mike/diaspora/commit/b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327",
        "author": {
            "name": "Jordi Mallach",
            "email": "jordi@softcatala.org"
        },
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(user_story.project, payload)
    ev_hook.process_event()

    # Status changed
    user_story = UserStory.objects.get(id=user_story.id)
    assert user_story.status.id == new_status.id

    # VcsEvent created
    vcs_events = VcsEvent.objects.filter(project=user_story.project, item_ref=user_story.ref)
    assert vcs_events.count() == 1
    event = vcs_events.first()
    assert event.event_type == VcsEventType.commit
    assert event.platform == VcsPlatform.gitlab
    assert event.item_type == "userstories.userstory"
    assert event.data["commit_id"] == "b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327"
    assert event.data["commit_url"] == "http://example.com/mike/diaspora/commit/b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327"
    assert event.data["commit_message"] == "test TG-%s #%s ok" % (user_story.ref, new_status.slug)
    assert event.vcs_user_name == "Jordi Mallach"


def test_push_event_creates_vcs_event_on_mention(client):
    creation_status = f.IssueStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_issues"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    issue = f.IssueFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    take_snapshot(issue, user=creation_status.project.owner)

    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s ok" % (issue.ref),
        "id": "b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327",
        "url": "http://example.com/mike/diaspora/commit/b6568db1bc1dcd7f8b4d5a946b0b91f9dacd7327",
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(issue.project, payload)
    ev_hook.process_event()

    # VcsEvent created
    vcs_events = VcsEvent.objects.filter(project=issue.project, item_ref=issue.ref)
    assert vcs_events.count() == 1
    event = vcs_events.first()
    assert event.event_type == VcsEventType.commit
    assert event.platform == VcsPlatform.gitlab
    assert event.item_type == "issues.issue"


def test_push_event_creates_vcs_event_for_epic(client):
    creation_status = f.EpicStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_epics"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.EpicStatusFactory(project=creation_status.project)
    epic = f.EpicFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (epic.ref, new_status.slug),
        "id": "abc123",
        "url": "http://example.com/mike/diaspora/commit/abc123",
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(epic.project, payload)
    ev_hook.process_event()

    vcs_events = VcsEvent.objects.filter(project=epic.project, item_ref=epic.ref)
    assert vcs_events.count() == 1
    assert vcs_events.first().item_type == "epics.epic"


def test_push_event_creates_vcs_event_for_task(client):
    creation_status = f.TaskStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_tasks"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.TaskStatusFactory(project=creation_status.project)
    task = f.TaskFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (task.ref, new_status.slug),
        "id": "abc123",
        "url": "http://example.com/mike/diaspora/commit/abc123",
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(task.project, payload)
    ev_hook.process_event()

    vcs_events = VcsEvent.objects.filter(project=task.project, item_ref=task.ref)
    assert vcs_events.count() == 1
    assert vcs_events.first().item_type == "tasks.task"


def test_push_event_creates_multiple_vcs_events(client):
    creation_status = f.IssueStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_issues"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.IssueStatusFactory(project=creation_status.project)
    issue1 = f.IssueFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    issue2 = f.IssueFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s TG-%s #%s ok" % (
            issue1.ref, new_status.slug, issue2.ref, new_status.slug
        ),
        "id": "abc123",
        "url": "http://example.com/mike/diaspora/commit/abc123",
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(issue1.project, payload)
    ev_hook.process_event()

    assert VcsEvent.objects.filter(project=issue1.project).count() == 2
    assert VcsEvent.objects.filter(item_ref=issue1.ref).count() == 1
    assert VcsEvent.objects.filter(item_ref=issue2.ref).count() == 1


def test_push_event_status_change_and_mention_creates_one_vcs_event(client):
    """When a commit has both TG-N #status and TG-N, only one VcsEvent is created
    (the status change consumes the ref, so the mention is skipped)."""
    creation_status = f.IssueStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_issues"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.IssueStatusFactory(project=creation_status.project)
    issue = f.IssueFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "TG-%s #%s and also TG-%s" % (issue.ref, new_status.slug, issue.ref),
        "id": "abc123",
        "url": "http://example.com/commit/abc123",
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(issue.project, payload)
    ev_hook.process_event()

    # Only one VcsEvent because the ref was already consumed by status change
    assert VcsEvent.objects.filter(item_ref=issue.ref).count() == 1


#
# API TESTS
#

def test_vcs_events_api_retrieve_userstory(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    user_story = f.UserStoryFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={"commit_id": "abc123", "commit_url": "http://example.com/commit/abc123"},
        vcs_user_name="John",
    )
    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.pull_request,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={"pr_number": 42, "pr_url": "http://example.com/pr/42"},
    )

    client.login(user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url)

    assert response.status_code == 200
    assert len(response.data) == 2
    assert response.data[0]["event_type"] == VcsEventType.pull_request  # newest first
    assert response.data[1]["event_type"] == VcsEventType.commit


def test_vcs_events_api_filter_by_event_type(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    user_story = f.UserStoryFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )
    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.pull_request,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )

    client.login(user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url + "?event_type=commit")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["event_type"] == VcsEventType.commit


def test_vcs_events_api_filter_by_platform(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    user_story = f.UserStoryFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )
    create_vcs_event(
        project=project,
        platform_slug="github",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )

    client.login(user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url + "?platform=gitlab")

    assert response.status_code == 200
    assert len(response.data) == 1
    assert response.data[0]["platform"] == VcsPlatform.gitlab


def test_vcs_events_api_retrieve_issue(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    issue = f.IssueFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=issue.ref,
        item_type="issues.issue",
        data={"commit_id": "abc123"},
    )

    client.login(user)
    url = reverse("issue-vcs-events-detail", args=[issue.id])
    response = client.get(url)

    assert response.status_code == 200
    assert len(response.data) == 1


def test_vcs_events_api_retrieve_task(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    task = f.TaskFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=task.ref,
        item_type="tasks.task",
        data={},
    )

    client.login(user)
    url = reverse("task-vcs-events-detail", args=[task.id])
    response = client.get(url)

    assert response.status_code == 200
    assert len(response.data) == 1


def test_vcs_events_api_retrieve_epic(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    epic = f.EpicFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=epic.ref,
        item_type="epics.epic",
        data={},
    )

    client.login(user)
    url = reverse("epic-vcs-events-detail", args=[epic.id])
    response = client.get(url)

    assert response.status_code == 200
    assert len(response.data) == 1


def test_vcs_events_api_no_events_returns_empty(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    user_story = f.UserStoryFactory.create(project=project, owner=user)

    client.login(user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url)

    assert response.status_code == 200
    assert len(response.data) == 0


def test_vcs_events_api_does_not_leak_across_items(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    us1 = f.UserStoryFactory.create(project=project, owner=user)
    us2 = f.UserStoryFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=us1.ref,
        item_type="userstories.userstory",
        data={},
    )

    client.login(user)

    url1 = reverse("userstory-vcs-events-detail", args=[us1.id])
    response1 = client.get(url1)
    assert len(response1.data) == 1

    url2 = reverse("userstory-vcs-events-detail", args=[us2.id])
    response2 = client.get(url2)
    assert len(response2.data) == 0


def test_vcs_events_api_list_returns_404(client):
    client.login(f.UserFactory.create())
    url = reverse("userstory-vcs-events-list")
    response = client.get(url)
    assert response.status_code == 404


def test_vcs_events_api_anonymous_private_project(client):
    project = f.ProjectFactory.create(is_private=True, anon_permissions=[], public_permissions=[])
    user_story = f.UserStoryFactory.create(project=project, owner=project.owner)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )

    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url)
    assert response.status_code == 401


def test_vcs_events_api_non_member_private_project(client):
    project = f.ProjectFactory.create(is_private=True, anon_permissions=[], public_permissions=[])
    other_user = f.UserFactory.create()
    user_story = f.UserStoryFactory.create(project=project, owner=project.owner)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={},
    )

    client.login(other_user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url)
    assert response.status_code == 403


def test_vcs_events_api_response_structure(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)
    user_story = f.UserStoryFactory.create(project=project, owner=user)

    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=user_story.ref,
        item_type="userstories.userstory",
        data={"commit_id": "abc123", "commit_url": "http://example.com/commit/abc123"},
        vcs_user_name="John Smith",
        vcs_user_url="http://example.com/john",
        user=user,
    )

    client.login(user)
    url = reverse("userstory-vcs-events-detail", args=[user_story.id])
    response = client.get(url)

    assert response.status_code == 200
    event_data = response.data[0]

    # Check all expected fields are present
    assert "id" in event_data
    assert "project" in event_data
    assert "created_at" in event_data
    assert "event_type" in event_data
    assert "platform" in event_data
    assert "item_ref" in event_data
    assert "item_type" in event_data
    assert "data" in event_data
    assert "vcs_user_name" in event_data
    assert "vcs_user_url" in event_data
    assert "user" in event_data

    assert event_data["project"] == project.id
    assert event_data["event_type"] == VcsEventType.commit
    assert event_data["platform"] == VcsPlatform.gitlab
    assert event_data["item_ref"] == user_story.ref
    assert event_data["data"]["commit_id"] == "abc123"
    assert event_data["vcs_user_name"] == "John Smith"
    assert event_data["user"]["id"] == user.id


#
# MODEL TESTS
#

def test_vcs_event_ordering():
    project = f.ProjectFactory.create()

    event1 = create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={"commit_id": "first"},
    )
    event2 = create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={"commit_id": "second"},
    )

    events = list(VcsEvent.objects.all())
    # Default ordering is -created_at (newest first)
    assert events[0].id == event2.id
    assert events[1].id == event1.id


def test_vcs_event_cascade_delete_on_project():
    project = f.ProjectFactory.create()
    create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={},
    )
    assert VcsEvent.objects.count() == 1

    project.delete()
    assert VcsEvent.objects.count() == 0


def test_vcs_event_user_set_null_on_delete():
    project = f.ProjectFactory.create()
    user = f.UserFactory.create()
    event = create_vcs_event(
        project=project,
        platform_slug="gitlab",
        event_type=VcsEventType.commit,
        item_ref=1,
        item_type="userstories.userstory",
        data={},
        user=user,
    )
    assert event.user == user

    user.delete()
    event.refresh_from_db()
    assert event.user is None


#
# NOTIFICATIONS_ENABLED TESTS
#

def test_push_event_notifications_enabled_by_default(client):
    """By default, notifications are sent (backwards compatible)."""
    creation_status = f.UserStoryStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_us"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.UserStoryStatusFactory(project=creation_status.project)
    user_story = f.UserStoryFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (user_story.ref, new_status.slug),
        "id": "abc123",
        "url": "http://example.com/commit/abc123",
        "author": {"name": "Test", "email": "test@test.com"},
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(user_story.project, payload)
    ev_hook.process_event()

    assert len(mail.outbox) == 1


def test_push_event_notifications_disabled(client):
    """When notifications_enabled=false in module config, no emails are sent."""
    creation_status = f.UserStoryStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_us"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.UserStoryStatusFactory(project=creation_status.project)
    user_story = f.UserStoryFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )

    # Configure gitlab module with notifications_enabled=false
    f.ProjectModulesConfigFactory(
        project=creation_status.project,
        config={
            "gitlab": {
                "secret": "test-secret",
                "notifications_enabled": False,
            }
        }
    )

    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (user_story.ref, new_status.slug),
        "id": "abc123",
        "url": "http://example.com/commit/abc123",
        "author": {"name": "Test", "email": "test@test.com"},
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(user_story.project, payload)
    ev_hook.process_event()

    # Status still changed
    user_story = UserStory.objects.get(id=user_story.id)
    assert user_story.status.id == new_status.id

    # VcsEvent still created
    assert VcsEvent.objects.filter(item_ref=user_story.ref).count() == 1

    # But no email notifications sent
    assert len(mail.outbox) == 0


def test_push_event_mention_notifications_disabled(client):
    """When notifications_enabled=false, mention events don't send emails either."""
    creation_status = f.IssueStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_issues"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    issue = f.IssueFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )
    take_snapshot(issue, user=creation_status.project.owner)

    f.ProjectModulesConfigFactory(
        project=creation_status.project,
        config={
            "gitlab": {
                "secret": "test-secret",
                "notifications_enabled": False,
            }
        }
    )

    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s ok" % (issue.ref),
        "id": "abc123",
        "url": "http://example.com/commit/abc123",
        "author": {"name": "Test", "email": "test@test.com"},
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(issue.project, payload)
    ev_hook.process_event()

    # VcsEvent still created
    assert VcsEvent.objects.filter(item_ref=issue.ref).count() == 1

    # No email
    assert len(mail.outbox) == 0


def test_push_event_notifications_enabled_explicitly(client):
    """When notifications_enabled=true explicitly, emails are sent."""
    creation_status = f.UserStoryStatusFactory()
    role = f.RoleFactory(project=creation_status.project, permissions=["view_us"])
    f.MembershipFactory(project=creation_status.project, role=role, user=creation_status.project.owner)
    new_status = f.UserStoryStatusFactory(project=creation_status.project)
    user_story = f.UserStoryFactory.create(
        status=creation_status,
        project=creation_status.project,
        owner=creation_status.project.owner,
    )

    f.ProjectModulesConfigFactory(
        project=creation_status.project,
        config={
            "gitlab": {
                "secret": "test-secret",
                "notifications_enabled": True,
            }
        }
    )

    payload = deepcopy(push_base_payload)
    payload["commits"] = [{
        "message": "test TG-%s #%s ok" % (user_story.ref, new_status.slug),
        "id": "abc123",
        "url": "http://example.com/commit/abc123",
        "author": {"name": "Test", "email": "test@test.com"},
    }]
    payload["total_commits_count"] = 1

    mail.outbox = []
    ev_hook = event_hooks.PushEventHook(user_story.project, payload)
    ev_hook.process_event()

    assert len(mail.outbox) == 1
