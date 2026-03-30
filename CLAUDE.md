# taiga-back — project knowledge for Claude

## What this project is

Django REST API backend for Taiga — an open-source agile project management platform.
Python 3.14, Django 5.2 LTS, PostgreSQL, Celery/Redis.

## Running tests

```bash
.venv/bin/python -m pytest -x   # full suite (~1700 tests, ~25 min)
.venv/bin/python -m pytest tests/integration/test_X.py::test_name -x --tb=short
```

PREFER not to run full test suite! 

pytest is NOT in requirements.in — install full set for development from [requirements-devel.in](requirements-devel.in):

`DJANGO_SETTINGS_MODULE = tests.config` is set in `pytest.ini`.

## Project layout

```
taiga/
  auth/               JWT auth
  base/               core framework layer
    api/              base ViewSet/Serializer/Router classes
    jinja2_env.py     Jinja2 environment (globals, filters, i18n)
    mails.py          email sending (TemplateMail, MagicMailBuilder)
    sites.py          multi-site config (replaces django-sites)
    storage.py        FileSystemStorage
    utils/            db, urls, thumbnails, text, iterators…
  events/             PostgreSQL LISTEN/NOTIFY push events
  export_import/      project export/import
  front/              sitemaps, frontend URL helpers
    templatetags/functions.py   re-exports resolve, parse_and_format_date
    urls.py           dict of frontend URL patterns
  hooks/              VCS webhook handlers
    event_hooks.py    BasePushEventHook — processes TG-N refs, creates VcsEvent
    github/gitlab/bitbucket/gogs/
  importers/          Trello, Jira, GitHub, Asana importers
  mdrender/           Markdown rendering with custom extensions
  permissions/        permission primitives
  projects/           main domain
    models.py         Project, Membership, statuses, priorities…
    api.py            all REST ViewSets
    attachments/
    custom_attributes/
    epics/
    history/          HistoryEntry model, take_snapshot(), OCC
    issues/
    milestones/
    notifications/    email notifications on changes
    tasks/
    userstories/
    vcs/              VCS events (NEW — see below)
    wiki/
  searches/
  stats/
  timeline/
  users/
  webhooks/           outgoing webhooks
settings/
  common.py           main settings (import everything from here)
  config.py           runtime overrides (not in git, use .example as template)
tests/
  factories.py        Factory Boy factories for all models
  integration/        DB-hitting integration tests
  unit/               pure unit tests
  config.py           test settings (extends common.py)
```

## Key settings (settings/common.py)

```python
SITES = {
    "api":   {"domain": "localhost:8000", "scheme": "http", "name": "api"},
    "front": {"domain": "localhost:9001", "scheme": "http", "name": "front"},
}
SITE_ID = "api"   # used by taiga.base.sites.get_current()
```

No `django.contrib.sites` — uses `taiga.base.sites` (thin wrapper over `settings.SITES`).

**Template engine** — built-in `django.template.backends.jinja2.Jinja2`:
- `APP_DIRS = False`; all `<app>/templates/` dirs collected via `glob` in `DIRS`
- `autoescape = False` (subject lines must not be HTML-escaped)
- environment factory: `taiga.base.jinja2_env.environment`

**Email** — standard Django `EMAIL_BACKEND` (no djmail):
- `settings.EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"` in dev
- `TemplateMail` / `MagicMailBuilder` in `taiga/base/mails.py`

## Removed third-party packages & replacements

| Removed | Replaced by |
|---------|-------------|
| `django-jinja` | `django.template.backends.jinja2.Jinja2` + `taiga/base/jinja2_env.py` |
| `django-sites` | `taiga/base/sites.py` |
| `djmail` | `taiga/base/mails.py` (`TemplateMail`, `MagicMailBuilder`) |
| `premailer` | `css-inline` (Rust, used in `TemplateMail._build_message`) |

## Jinja2 environment globals/filters

Registered in `taiga/base/jinja2_env.py`:

| Name | Type | Source |
|------|------|--------|
| `_`, `gettext`, `ngettext`, `pgettext` | globals | Django i18n |
| `sr` | global | `sr.sr` (django-sr string replacement) |
| `resolve_front_url` | global | builds `{scheme}//{domain}{url}` for frontend |
| `verbose_name` | global | field verbose name from `_meta` |
| `lists_diff` | global | diff of two lists (removes None) |
| `mdrender` | global | Markdown → HTML (lazy import to break cycle) |
| `parse_and_format_date` | filter | `%Y-%m-%d` → `%d %b %Y` |

Extensions: `jinja2.ext.i18n` (enables `{% trans %}` / `{% blocktrans %}`).

`taiga/front/templatetags/functions.py` re-exports `resolve` and `parse_and_format_date`
for the 20+ places in the codebase that import directly from there.

## Email sending

```python
from taiga.base.mails import mail_builder, InlineCSSTemplateMail

# Simple send
email = mail_builder.registered_user(user, {"user": user})
email.send()

# With custom headers (used in notifications/services.py)
email.send(user.email, context, headers={"Message-ID": "...", "In-Reply-To": "..."})

# djmail's InlineCSSTemplateMail pattern still works:
cls = type("InlineCSSTemplateMail", (InlineCSSTemplateMail,), {"name": "my_template"})
cls().send(email, context)
```

Templates: `emails/<name>-subject.jinja`, `emails/<name>-body-html.jinja`, `emails/<name>-body-text.jinja`

## VCS events app (taiga/projects/vcs/)

New app added to track commits, branches, PRs, pipelines linked to Taiga items.
Stored **separately from History** — displayed in a dedicated frontend tab.

```python
from taiga.projects.vcs.services import create_vcs_event
from taiga.projects.vcs.choices import VcsEventType, VcsPlatform

create_vcs_event(
    project=project,
    platform_slug="gitlab",           # "github"|"gitlab"|"bitbucket"|"gogs"
    event_type=VcsEventType.commit,   # commit|branch|pull_request|pipeline
    item_ref=42,                       # ref number within project
    item_type="userstories.userstory", # "issues.issue"|"tasks.task"|"epics.epic"
    data={"commit_id": "abc123", "commit_url": "...", "commit_message": "..."},
    vcs_user_name="John",
    user=taiga_user,                  # optional resolved Taiga user
)
```

**API endpoints** (read-only, `view_project` permission):
```
GET /api/v1/vcs/events/userstory/{id}?event_type=commit&platform=gitlab
GET /api/v1/vcs/events/issue/{id}
GET /api/v1/vcs/events/task/{id}
GET /api/v1/vcs/events/epic/{id}
```

VcsEvent enum values:
- `event_type`: 1=commit, 2=branch, 3=pull_request, 4=pipeline
- `platform`: 1=github, 2=gitlab, 3=bitbucket, 4=gogs

See `taiga/projects/vcs/README.md` for full API docs and frontend integration guide.

## Notification suppression from VCS hooks

Set `notifications_enabled: false` in project module config to suppress emails
while still creating VcsEvents and history entries:

```
PATCH /api/v1/projects/{id}/modules
{"gitlab": {"secret": "...", "notifications_enabled": false}}
```

## History system

`HistoryEntry` in `taiga/projects/history/`. Every model change is snapshotted:

```python
from taiga.projects.history.services import take_snapshot, get_history_queryset_by_model_instance

take_snapshot(obj, user=user, comment="optional comment")
qs = get_history_queryset_by_model_instance(obj)
```

Uses OCC (Optimistic Concurrency Control) via `version` field — pass `version` in
PATCH requests to prevent conflicting updates.

## Custom attributes

Two-step: define attribute → set value.

```
POST /api/v1/userstory-custom-attributes    {"name": "Sprint Goal", "type": "text", "project": 1}
PATCH /api/v1/userstories/custom-attributes-values/{us_id}
      {"attributes_values": {"<attr_id>": "value"}, "version": 1}
```

Types: `text`, `multiline`, `richtext`, `date`, `url`, `dropdown`, `checkbox`, `number`.

## Testing conventions

```python
import pytest
from copy import deepcopy
from django.urls import reverse
from django.core import mail
from taiga.base.utils import json
from .. import factories as f

pytestmark = pytest.mark.django_db   # or pytest.mark.django_db(transaction=True)

def test_something(client):
    project = f.ProjectFactory.create()
    user = project.owner
    role = f.RoleFactory(project=project, permissions=["view_project"])
    f.MembershipFactory(project=project, user=user, role=role)

    client.login(user)
    url = reverse("some-viewset-detail", args=[obj.id])
    response = client.get(url)
    assert response.status_code == 200

    # JSON POST
    response = client.json.post(url, json.dumps(data))
    assert response.status_code == 201
```

Key factories: `f.ProjectFactory`, `f.UserFactory`, `f.RoleFactory`, `f.MembershipFactory`,
`f.UserStoryFactory`, `f.IssueFactory`, `f.TaskFactory`, `f.EpicFactory`,
`f.UserStoryStatusFactory`, `f.IssueStatusFactory`, `f.TaskStatusFactory`, `f.EpicStatusFactory`,
`f.ProjectModulesConfigFactory`, `f.WebhookFactory`, `f.HistoryEntryFactory`.

Helper factories with auto-dependencies: `f.create_project()`, `f.create_userstory()`,
`f.create_issue()`, `f.create_task()`.

## Common patterns

**Get project module config** (used in hooks):
```python
from taiga.projects.services import get_modules_config
config = get_modules_config(project)
gitlab_config = config.config.get("gitlab", {})
notifications_enabled = gitlab_config.get("notifications_enabled", True)
```

**Reverse with absolute URL**:
```python
from taiga.base.utils.urls import reverse
url = reverse("userstories-detail", args=[us.id])  # returns absolute URL using settings.SITES["api"]
```

**Frontend URL**:
```python
from taiga.front.templatetags.functions import resolve
url = resolve("userstory", project.slug, us.ref)  # uses settings.SITES["front"]
```

## Django migration commands

```bash
.venv/bin/python manage.py makemigrations
.venv/bin/python manage.py migrate
.venv/bin/python manage.py createsuperuser
.venv/bin/python manage.py test_emails        # send test emails (management command)
```

## Planned upgrade path (from PROJECT_KNOWLEDGE.md)

- [x] Phase 1: Remove django-jinja, django-sites, djmail, premailer
- [x] Phase 2: Django 4.2 → 5.2 (fix `index_together` deprecations in models)
- [x] Phase 3: Python 3.11 → 3.14+
- [ ] Phase 4: Full Django 5 feature adoption
