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
| `OIDC_RP_CALLBACK_URL` | For OIDC | `""` | Callback URL registered with iyou_idp |
| `OIDC_OP_AUTHORIZATION_ENDPOINT` | For OIDC | `""` | iyou_idp auth URL |
| `OIDC_OP_TOKEN_ENDPOINT` | For OIDC | `""` | iyou_idp token URL |
| `OIDC_OP_USER_ENDPOINT` | For OIDC | `""` | iyou_idp userinfo URL |
| `TALK_BASE_DOMAIN` | No | `talk.iyou.me` | Base domain for geographic routing |
| `JITSI_DOMAIN` | No | `https://meet.iyou.me/` | Jitsi Meet cluster base URL |

OIDC variables are empty by default. Login features (`/oidc/`) will fail until
you point them at a running `iyou_idp` instance and configure matching client
in both apps.

Authentication uses PKCE (Proof Key for Code Exchange) — no client secret is
required. The client generates a cryptographically random `code_verifier` on
each auth request, stores it in the session with a 5-minute TTL, and sends the
SHA-256 `code_challenge` to the provider. On callback, the verifier is popped
from the session and sent with the token-exchange POST.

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
│       ├── auth_backends.py # IYouOIDCBackend (subclass of mozilla-django-oidc)
│       ├── auth_pkce.py     # PKCE views + verifier cleanup middleware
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

## PKCE OIDC Authentication

Authentication follows the PKCE (RFC 7636) extension to the Authorization Code
flow. No static client secret is used.

### Flow

1. **Initiation** — `PKCEOIDCAuthenticationRequestView` generates a 64-byte
   `secrets.token_urlsafe()` verifier, SHA-256 hashes it to a base64url
   `code_challenge`, stores `{"verifier": ..., "ts": now}` in the session under
   `_pkce_cv`, and redirects to the OP with `code_challenge=S256`.

2. **Callback** — `PKCEOIDCAuthenticationCallbackView` extracts the
   authorization code, pops the `_pkce_cv` from session, and injects the
   `code_verifier` into the back-channel token-exchange POST before delegating
   to the `mozilla-django-oidc` token handler.

3. **Cleanup** — `PKCEVerifierCleanupMiddleware` runs on every request and
   deletes `_pkce_cv` entries whose timestamp exceeds 300 seconds (5 minutes).

### URL Endpoints

| Path | View | Name |
|------|------|------|
| `/oidc/authenticate/` | `PKCEOIDCAuthenticationRequestView` | `oidc_authentication_init` |
| `/oidc/callback/` | `PKCEOIDCAuthenticationCallbackView` | `oidc_authentication_callback` |
| `/oidc/logout/` | `mozilla-django-oidc` default | `oidc_logout` |

### Middleware Order

```
apps.core.middleware.GeographicRoutingMiddleware
apps.core.auth_pkce.PKCEVerifierCleanupMiddleware
```

The cleanup middleware is placed after `SessionMiddleware` and
`AuthenticationMiddleware` (both Django defaults) so the session is available.

### Testing Locally

Without a running `iyou_idp`, use the mock login (only when `DEBUG=True`):

```
http://127.0.0.1:8008/auth/mock-local-login/
```

This creates (or retrieves) a user with the fixed DID
`did:key:z6MkuTestingPeerLocalNode` and logs them in directly.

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

## Vault Message Envelope Payload Contracts

The `iyou_talk` client communicates with the local `iyou_home` vault through a
WebSocket bridge at `ws://127.0.0.1:9001`. Messages are JSON-encoded objects
with a `type` discriminator.

### OMNI_VAULT_LOAD

Requests a stored value from the vault by app namespace and key.

```json
{
  "type": "OMNI_VAULT_LOAD",
  "app": "talk",
  "key": "pinned_groups"
}
```

| Field | Type | Description |
|-------|------|-------------|
| `app` | string | Namespace — `"talk"` for all iyou_talk vault entries |
| `key` | string | Value key — `"pinned_groups"` for room pins, `"journal_{slug}"` for per-room journal notes |

### OMNI_VAULT_SAVE

Persists a value to the vault under the given app/key path.

```json
{
  "type": "OMNI_VAULT_SAVE",
  "app": "talk",
  "key": "pinned_groups",
  "value": [
    {"slug": "my-group", "name": "My Group", "classification": "COGS", "topic_tag": "#mental-health"}
  ]
}
```

```json
{
  "type": "OMNI_VAULT_SAVE",
  "app": "talk",
  "key": "journal_my-group",
  "value": "Reflection text content..."
}
```

| Field | Type | Description |
|-------|------|-------------|
| `value` | array or string | For `pinned_groups`: array of objects with `slug`, `name`, `classification`, `topic_tag`. For journal entries: raw string |

### OMNI_VAULT_DATA

Response sent by the vault bridge after a successful `OMNI_VAULT_LOAD`. The
`value` field mirrors the previously saved type.

```json
{
  "type": "OMNI_VAULT_DATA",
  "key": "pinned_groups",
  "value": [...]
}
```

### Data Architecture

- **Pinned groups** (`key = "pinned_groups"`): Array of group descriptor objects
  synced across dashboard and room views. The dashboard vault panel renders
  actionable `Enter Room` link cards from this array. Room detail views use it
  to toggle pin/unpin button state.
- **Journal notes** (`key = "journal_{slug}"`): A single plaintext string per
  room, stored with zero-knowledge properties — the vault has no access to the
  content beyond sealed local disk persistence. The textarea is disabled and
  the interface shows an amber offline warning if the bridge connection fails
  or is unavailable.

### Offline Behavior

If the WebSocket does not connect within ~3 seconds (dashboard) or fails before
data arrives (room detail), the UI enters an offline degredation mode:

- Dashboard vault panel shows `!! ENCLAVE OFFLINE: Local bookmarks ...`
- Room detail journal textarea is disabled with `!! ENCLAVE OFFLINE: Note
  interface locked ...`
- Pin button assumes unpinned state (`data-pinned="false"`)

### Bridge Initialization

Both the dashboard and room detail pages attempt a single WebSocket connection
on page load. The dashboard closes the connection after receiving
`OMNI_VAULT_DATA` (fire-and-forget). The room detail keeps the connection open
for bidirectional save operations and uses the same socket for both pin toggle
and journal save flows.

## Client-Side Trust Graph Calculations

The WoT (Web-of-Trust) system enables per-user client-side moderation of the
Nostr POGS feed without any server-side storage or moderator roles.

### Data Schema

State is persisted in two `localStorage` keys:

| Key | Type | Description |
|-----|------|-------------|
| `talk_wot_state` | `{"trusted":[], "muted":[]}` | Direct trust/mute pubkey arrays |
| `talk_wot_attestations` | `{"<trustedPubkey>": ["<mutedPubkey>", ...]}` | Simulated distance-2 attestation map |

### Rendering Pipeline (`renderEvent`)

Every incoming Nostr `kind:1` event passes through `renderEvent()`:

```
event → [Direct Mute?] ──yes──→ silently dropped, no DOM
         no
         ↓
       [Direct Trust?] ──yes──→ gold "❯ TRUSTED PEER" badge on label
         no
         ↓
       [Distance-2?] ──yes──→ 30% opacity, max-height collapse,
       (mutedByTrusted)        red warning bar, Declassify button
         no
         ↓
       Normal render with action buttons
```

### Action Buttons

- **Trust/Mute buttons** are injected below the note content for every non-self
  event. State toggles:
  - `[ ＋ Trust ]` (neutral) ↔ `[ − Untrust ]` (cyan trim)
  - `[ ✖ Mute ]` (red trim) ↔ `[ ＋ Unmute ]` (cyan trim)
- Clicking either button:
  1. Mutates `talkWoT.trusted` / `talkWoT.muted` (mutually exclusive — trusting
     auto-unmutes, muting auto-untrusts)
  2. Calls `rebuildMockAttestations()` to regenerate simulated distance-2
     attestations from the updated arrays
  3. Calls `saveWoTState()` to persist to `localStorage`
  4. Calls `refreshFeed()` which clears the DOM and re-renders all cached events
     from `eventCache` through the updated filter rules

### Distance-2 Simulation (`rebuildMockAttestations`)

Since the iyou_talk prototype does not yet parse Nostr `kind 1985` (label)
events from relays, distance-2 moderation is simulated by deriving attestation
sets from the local WoT state:

- For each pubkey in `talkWoT.trusted`, a subset of `talkWoT.muted` is assigned
  using an index-based modulo partition:
  ```js
  mockAttestations[tp] = talkWoT.muted.filter(function(_, mi) {
    return (mi + idx) % divisor === 0;
  });
  ```
- This means: **if you trust someone, the system simulates that they have muted
  some of the same peers you muted**.
- Events from authors found in any `mockAttestations[...]` set (but not directly
  in `talkWoT.muted`) are rendered with the Distance-2 treatment.

### Event Cache (`eventCache`)

All events pushed through `appendEvent()` are stored in the `eventCache` array.
This enables `refreshFeed()` to re-render the entire feed from scratch without
re-subscribing to the Nostr relay. The cache is in-memory only (not persisted)
and is rebuilt on each page load from the relay subscription.

### Offline-Independent

The WoT system requires no bridge connection and no server round-trip.
It operates purely on `localStorage` reads/writes and the in-memory
`eventCache`. This ensures moderation state survives browser restarts and
works even when the local `iyou_home` vault bridge is unavailable.

## Adding a New App to the Ecosystem Bar

Edit `templates/includes/_ecosystem_bar.html` and insert a new entry:

```html
<span class="text-slate-800">/</span>
<a href="https://yourapp.iyou.me" class="hover:text-white ...">yourapp</a>
```

Use `text-white font-bold tracking-normal` for the active app.

## Phase 4 Architecture: W3C Licensure Validation

The POIS (Professional-Oriented Individual Support) flow enforces cryptographic
proof of professional licensure before granting access to a 1-on-1 consultation
session. The validation engine lives entirely on the Django server side and
operates on W3C Verifiable Credential payloads stored in the
`ProfessionalProvider.verifiable_credentials` JSONField.

### Credential Payload Schema

A valid professional registration requires a W3C Verifiable Credential object
with the following structure:

```json
{
  "@context": ["https://www.w3.org/2018/credentials/v1"],
  "type": ["VerifiableCredential", "MedicalLicensureCredential"],
  "issuer": "did:web:iyou.idp",
  "issuanceDate": "2025-01-01T00:00:00Z",
  "expirationDate": "2027-01-01T00:00:00Z",
  "credentialSubject": {
    "id": "did:key:z6Mkprovider",
    "licenseNumber": "LIC-12345",
    "jurisdiction": "IL",
    "profession": "Licensed Clinical Social Worker"
  },
  "proof": {
    "type": "Ed25519Signature2020",
    "created": "2025-01-01T00:00:00Z",
    "verificationMethod": "did:web:iyou.idp#key-1",
    "proofPurpose": "assertionMethod",
    "proofValue": "z58DAdFfa9SkqZMVPxAQpic7ndTn21DgAyE2MCWCL"
  }
}
```

| Property | Required | Type | Validation Rule |
|----------|----------|------|-----------------|
| `type` | Yes | `string[]` or `string` | Must include `MedicalLicensureCredential` or `ProfessionalSupportCredential` |
| `issuer` | Yes | `string` | Non-empty DID or URI string |
| `credentialSubject` | Yes | `object` | Must be a JSON object (content not validated structurally) |
| `proof` | Yes | `object` | Must be a JSON object containing signature data |
| `expirationDate` | No | `string` or `int/float` | ISO-8601 datetime string or epoch timestamp; if present, must not be in the past |

### Verification Engine (`verify_professional_credential`)

Located in `apps/core/utils.py`. Accepts a `ProfessionalProvider` instance and
returns a `(is_valid: bool, status_message: str)` tuple.

**Validation pipeline:**

```
provider.verifiable_credentials
    ↓
[Empty/None check] ──fail──→ EMPTY_CREDENTIALS
    ↓ pass
[JSON parse (if string)] ──fail──→ MALFORMED_JSON
    ↓ pass
[Mandatory property check: type, issuer, credentialSubject, proof]
    ↓ fail ──→ MISSING_PROPERTY: '<prop>'
    ↓ pass
[Type token matching against ACCEPTED_CREDENTIAL_TYPES]
    ↓ fail ──→ UNSUPPORTED_TYPE
    ↓ pass
[Issuer non-empty string check]
    ↓ fail ──→ INVALID_ISSUER
    ↓ pass
[credentialSubject is dict check]
    ↓ fail ──→ INVALID_SUBJECT
    ↓ pass
[proof is dict check]
    ↓ fail ──→ INVALID_PROOF
    ↓ pass
[expirationDate temporal guard]
    ↓ fail ──→ EXPIRED_CREDENTIAL
    ↓ pass
[DEBUG logging if settings.DEBUG]
    ↓
(True, "VALID: ...")
```

### Runtime Data Flow

```
User clicks "Schedule Consultation"
        │
        ▼
POISDirectoryView.get_queryset()
    → filters ProfessionalProvider by is_verified_professional=True
    → runs verify_professional_credential() on each
    → only providers returning (True, ...) render in the list
        │
        ▼
User selects provider → GET /pois/gate/<pk>/
        │
        ▼
POISIntakeGateView.get_context_data()
    → calls verify_professional_credential(self.object)
    → injects credential_valid + credential_status into template context
        │
        ├── [credential_valid=True]  → renders mandatory reporter notice + confirm form
        │
        └── [credential_valid=False] → renders terminal error badge:
              "!! CRITICAL INFRASTRUCTURE ALARM: Practitioner Licensure
               Cryptographically Invalid or Expired. Access Aborted."
              Submit form is disabled via pointer-events:none + disabled attr
        │
        ▼ (POST with valid credential)
POISIntakeGateView.post()
    → re-validates credential (belt-and-suspenders)
    → sets session['pois_gate_passed'] = provider.pk
    → redirects to POISConnectView
        │
        ▼
POISConnectView.dispatch()
    → verifies session['pois_gate_passed'] matches provider pk
    → renders Jitsi video session with deterministic room URL
```

### Accepted Credential Types

| Token | Description |
|-------|-------------|
| `MedicalLicensureCredential` | Standard medical/clinical licensure attestation from `iyou_idp` |
| `ProfessionalSupportCredential` | Fallback credential type for allied professional support roles |

### Temporal Guard Details

- `expirationDate` is optional — if absent, the credential is treated as
  non-expiring for structural validation purposes.
- ISO-8601 strings with `Z` suffix are converted to timezone-aware UTC datetimes.
- Epoch integer timestamps (seconds since 1970-01-01T00:00:00Z) are also accepted.
- The comparison uses `datetime.now(timezone.utc) >= exp_date` — meaning a credential
  that expires *exactly* at the current instant is rejected.

### DEBUG Sandbox Mode

When `settings.DEBUG = True`, the verification engine logs a structured message
at `INFO` level via the `apps.core.utils` logger:

```
[VC-VERIFY-DEBUG] provider_id=<pk> signature_present=<bool>
credential_types=<list> issuer=<str> — structural validation passed
(signature cryptographic verification deferred to production OP).
```

This enables sandbox development with mock payloads. The engine validates
structural correctness and temporal validity but defers cryptographic signature
verification to the production `iyou_idp` integration layer.
