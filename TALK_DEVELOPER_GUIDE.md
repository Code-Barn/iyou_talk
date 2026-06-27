# iyou_talk — Developer Guide

## Overview

`iyou_talk` is a mental health and community peer-support platform in the
iyou sovereign ecosystem. It operates as an OIDC Relying Party (Satellite App),
delegating authentication to the central `iyou_idp`.

### Operational Vectors

| Vector | Name | Scope | Purpose |
|--------|------|-------|---------|
| COGS | Community Oriented Group Support | Geographic (subdomain-routed) | Localized peer support groups |
| POGS | Public Oriented Group Support | Global (Nostr-aligned) | Global topic-matter peer groups |
| POIS | Professional/Public-Oriented Individual Support | 1-on-1 | Licensed professional consultations with mandatory reporter disclosure |

## Quick Start

```sh
uv sync
uv run python manage.py migrate
uv run python manage.py runserver 0.0.0.0:8008
```

Open http://127.0.0.1:8008/ — the dashboard renders without auth.

## Environment Variables

Copy `.env` (already created, gitignored) and configure:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DEBUG` | No | `False` | Django debug mode |
| `ALLOWED_HOSTS` | Yes | `[]` | Comma-separated allowed hosts |
| `DATABASE_URL` | No | `sqlite:///db.sqlite3` | Database connection string |
| `SECRET_KEY` | Yes | `insecure-dev-only` | Django secret key |
| `OIDC_RP_CLIENT_ID` | For OIDC | `""` | OIDC client ID from iyou_idp |
| `OIDC_RP_CLIENT_SECRET` | For OIDC | `""` | OIDC client secret |
| `OIDC_OP_AUTHORIZATION_ENDPOINT` | For OIDC | `""` | iyou_idp auth URL |
| `OIDC_OP_TOKEN_ENDPOINT` | For OIDC | `""` | iyou_idp token URL |
| `OIDC_OP_USER_ENDPOINT` | For OIDC | `""` | iyou_idp userinfo URL |
| `TALK_BASE_DOMAIN` | No | `talk.iyou.me` | Base domain for geographic routing |
| `JITSI_DOMAIN` | No | `https://meet.iyou.me/` | Jitsi Meet cluster base URL |

OIDC variables are empty by default. Login features (`/oidc/`) will fail until
you point them at a running `iyou_idp` instance and configure matching client
credentials in both apps.

## Project Layout

```
iyou_talk/
├── config/                  # Django settings, URL config, WSGI/ASGI entry points
│   ├── settings.py          # environ.Env-based settings
│   ├── urls.py              # URL dispatcher
│   ├── wsgi.py
│   └── asgi.py
├── apps/
│   └── core/                # Primary application module
│       ├── models.py        # User, SupportGroup, ProfessionalProvider
│       ├── views.py         # Dashboard, room, POIS directory/gate/connect
│       ├── utils.py         # Jitsi room URL generators
│       ├── middleware.py    # GeographicRoutingMiddleware
│       ├── auth_backends.py # IYouOIDCBackend
│       ├── context_processors.py
│       ├── admin.py
│       └── apps.py
├── templates/
│   ├── base.html            # Three-layer header + content block
│   ├── includes/
│   │   ├── _ecosystem_bar.html   # Level 0: sovereign mesh bar
│   │   └── _standard_header.html # Level 1: iyou_ app prefix + auth state
│   └── core/
│       ├── dashboard.html
│       ├── room_detail.html
│       ├── professionalprovider_list.html
│       ├── pois_intake_gate.html
│       └── pois_connect.html
├── manage.py
├── pyproject.toml
└── .env                     # Local environment (gitignored)
```

## Geographic Subdomain Routing

The `GeographicRoutingMiddleware` parses `request.get_host()` against
`TALK_BASE_DOMAIN`. Examples:

| Request Host | `request.geographic_scope` |
|---|---|
| `talk.iyou.me` | `None` (global) |
| `localhost:8008` | `None` (global) |
| `dkc.il.us.talk.iyou.me` | `dkc.il.us` |
| `www.talk.iyou.me` | `None` ("www" stripped) |

Scope-aware views filter COGS groups by this value.

## Header Architecture

Three layers in order:

1. **Level 0** — `_ecosystem_bar.html` Fixed top bar, hidden to 4px by default,
   expands on hover. Lists all iyou ecosystem apps with the active app
   (`talk`) bolded.

2. **Level 1** — `_standard_header.html` Shows `iyou_talk` + auth controls
   ("Sovereign Key Required / Sign In" or username + "Sign Out").

3. **Level 2** — Inline `<nav>` in `base.html` with app-specific links
   (Dashboard, Professional Network, Admin).

## Session Gating (POIS)

The POIS connect flow requires passing through the intake gate within the
same session:

```
POISDirectoryView  ──>  POISIntakeGateView  ──POST──>  POISConnectView
(/pois/)                (/pois/gate/<pk>/)              (/pois/connect/<pk>/)
```

The connect view checks `session['pois_gate_passed']` and redirects back to
the gate if not set. The gate presents mandatory reporter disclosure language.

## Jitsi Room URLs

- **Group rooms** (COGS/POGS): `SHA-256("{classification}:{slug}:{topic_tag}")`
  — deterministic per group
- **POIS rooms**: `SHA-256("pois:{user_sub}:{provider_id}")` — salted per
  user-provider pair

Room names are the first 32 hex chars of the digest, appended to `JITSI_DOMAIN`.

## Adding a New App to the Ecosystem Bar

Edit `templates/includes/_ecosystem_bar.html` and insert a new entry:

```html
<span class="text-slate-800">/</span>
<a href="https://yourapp.iyou.me" class="hover:text-white ...">yourapp</a>
```

Use `text-white font-bold tracking-normal` for the active app.
