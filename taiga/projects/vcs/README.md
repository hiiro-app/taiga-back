# taiga.projects.vcs

Stores VCS events (commits, branches, pull requests, pipelines) linked to Taiga items (user stories, tasks, issues, epics). Events are stored **separately from history and comments** so the frontend can render them in a dedicated tab.

## API

Read-only. Requires `view_project` permission. Results ordered by `-created_at`.

### Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| GET | `/api/v1/vcs/events/userstory/{id}` | VCS events for a user story |
| GET | `/api/v1/vcs/events/issue/{id}` | VCS events for an issue |
| GET | `/api/v1/vcs/events/task/{id}` | VCS events for a task |
| GET | `/api/v1/vcs/events/epic/{id}` | VCS events for an epic |

List endpoint (without id) returns `404`.

### Query params

| Param | Values |
|-------|--------|
| `event_type` | `commit`, `branch`, `pull_request`, `pipeline` |
| `platform` | `github`, `gitlab`, `bitbucket`, `gogs` |

### Response example

```
GET /api/v1/vcs/events/userstory/42?event_type=commit&platform=gitlab
```

```json
[
    {
        "id": 15,
        "project": 1,
        "created_at": "2026-03-14T10:30:00Z",
        "event_type": 3,
        "platform": 2,
        "item_ref": 42,
        "item_type": "userstories.userstory",
        "data": {
            "pr_number": 15,
            "pr_url": "http://gitlab.example.com/mike/repo/-/merge_requests/15",
            "pr_title": "Implement login page TG-42",
            "pr_state": "merged"
        },
        "vcs_user_name": "John Smith",
        "vcs_user_url": "http://gitlab.example.com/john",
        "user": { "id": 5, "username": "john", "name": "John Smith" }
    },
    {
        "id": 12,
        "project": 1,
        "created_at": "2026-03-13T14:22:00Z",
        "event_type": 1,
        "platform": 2,
        "item_ref": 42,
        "item_type": "userstories.userstory",
        "data": {
            "commit_id": "da1560886d4f094c3e6c9ef40349f7d38b5d27d7",
            "commit_url": "http://gitlab.example.com/mike/repo/commit/da15608...",
            "commit_message": "Fix login validation TG-42 #in-progress",
            "commit_short_message": "Fix login validation TG-42 #in-progress"
        },
        "vcs_user_name": "John Smith",
        "vcs_user_url": null,
        "user": null
    }
]
```

## Enum values

```
event_type: 1=commit  2=branch  3=pull_request  4=pipeline
platform:   1=github  2=gitlab  3=bitbucket     4=gogs
```

## `data` field structure by event_type

**commit** (1):
```json
{ "commit_id": "...", "commit_url": "...", "commit_message": "...", "commit_short_message": "..." }
```

**branch** (2):
```json
{ "branch_name": "feature/TG-42-login", "branch_url": "..." }
```

**pull_request** (3):
```json
{ "pr_number": 15, "pr_url": "...", "pr_title": "...", "pr_state": "opened" }
```

**pipeline** (4):
```json
{ "pipeline_id": 12345, "pipeline_url": "...", "pipeline_status": "success" }
```

## Frontend integration

Load VCS events on item detail pages via a separate request. Display in a **"VCS"** tab alongside "Activity" and "Comments".

```typescript
interface VcsEvent {
    id: number;
    project: number;
    created_at: string;
    event_type: number;
    platform: number;
    item_ref: number;
    item_type: string;
    data: Record<string, any>;
    vcs_user_name: string | null;
    vcs_user_url: string | null;
    user: { id: number; username: string; name: string } | null;
}

// Label maps for UI rendering
const EVENT_TYPE_LABELS: Record<number, string> = {
    1: "Commit", 2: "Branch", 3: "Pull Request", 4: "Pipeline",
};
const PLATFORM_LABELS: Record<number, string> = {
    1: "GitHub", 2: "GitLab", 3: "Bitbucket", 4: "Gogs",
};
```

```coffeescript
# CoffeeScript resource (taiga-front)
Resource = ($repo, $urls) ->
    _get = (itemType, itemId, filters) ->
        url = "#{$urls.api}/vcs/events/#{itemType}/#{itemId}"
        return $repo.queryRaw(url, filters or {})
    return {
        getByUserStory: (id, filters) -> _get("userstory", id, filters)
        getByIssue:     (id, filters) -> _get("issue", id, filters)
        getByTask:      (id, filters) -> _get("task", id, filters)
        getByEpic:      (id, filters) -> _get("epic", id, filters)
    }
```

## Disabling webhook notifications

Add `"notifications_enabled": false` to the platform module config to suppress email notifications from VCS hooks. VcsEvent records and history snapshots are still created.

```
PATCH /api/v1/projects/{project_id}/modules

{ "gitlab": { "secret": "...", "notifications_enabled": false } }
```

Default is `true`. Works for all platforms: `gitlab`, `github`, `bitbucket`, `gogs`.
