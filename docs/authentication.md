# Authentication and API access

[Back to README](../README.md)

## Required account and permissions

Create an API user through the [IAM portal](https://support.fortinet.com/iam).
Its permission profile must grant access to the Organization and/or IAM portal, and Asset Management for asset operations.
Some functionality requires Organization scope. Follow Fortinet's
[Adding an API user](https://docs.fortinet.com/document/forticloud/24.2.0/identity-access-management-iam/282341/adding-an-api-user)
guide and keep the downloaded credential file private.

## Authentication methods

The collection sends API credentials as JSON to
`https://customerapiauth.fortinet.com/api/v1/oauth/token` using
`grant_type: password`. The returned `access_token` is sent as
`Authorization: Bearer <access_token>` on API requests.
See [Accessing FortiAPIs](https://docs.fortinet.com/document/forticloud/26.2.0/identity-access-management-iam/19322/accessing-fortiapis).

Use `forticloud_username` (the API user ID) and `forticloud_password`,
or provide `forticloud_access_token`. Do not combine both methods.
The client ID defaults to `organization` for OU modules and `iam` for account
modules and `assetmanagement` for contract, license and product modules. Override `forticloud_client_id` with the client ID from the downloaded
credential file. Tokens must be valid for the target service and permission scope;
if supplying tokens for both APIs, use separate service-appropriate tokens.

Each module obtains its own token when using credentials. Tokens are not cached
across tasks, refreshed or revoked. Local cleanup clears the token and closes the
HTTP session. An expired externally supplied token must be replaced by the caller.
Store credentials and tokens in Ansible Vault. Password and token arguments use
Ansible's `no_log` protection; task results can still include account information.

## Connection settings

API calls always use `support.fortinet.com`; no host parameter is required or
accepted. OAuth uses the fixed Fortinet authentication endpoint shown above.
TLS verification is enabled by default. Omit `validate_certs` during normal use.
Only set `validate_certs: false` when deliberately disabling certificate checks.
`timeout` defaults to 30 seconds and must be positive. All requests use the same
TLS policy and timeout; redirects are rejected.

```yaml
# Exceptional configuration only; normally omit validate_certs entirely.
- name: Read account reference data with certificate checks disabled
  netauto.forticloud.account:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: common_data
    validate_certs: false
```

## API endpoints

| Service | Base URL |
| --- | --- |
| Organization API V1 | `https://support.fortinet.com/ES/api/organization/v1/` |
| IAM API V1 | `https://support.fortinet.com/ES/api/iam/v1/` |
| Asset Management V3 | `https://support.fortinet.com/ES/api/registration/v3/` |

### Limits and quotas

- Maximum 100 calls per minute
- Maximum 3000 calls per hour

Coordinate usage across API users, parallel playbooks and other API consumers
according to the service's quota scope. These limits are not an invitation to
run at the maximum continuously. The collection provides no global rate limiter.
Lookup and authentication calls add to workflow traffic. HTTP errors, including
429, fail the module. No automatic retries are made for mutating requests.
HTTP 200 responses normally require integer `status: 0` and no API error.
Product registration additionally returns completed, partial or unfulfilled
outcomes; see [registration outcomes](asset_management.md#registration-outcomes-and-limits).
HTTP errors include the API's top-level, error and per-product messages when
available as JSON. Failures also expose `api_status`, `api_error_code` and
`api_messages` when returned by the service. Echoed tokens and secret fields
are masked; raw response bodies and non-JSON error pages are not displayed.
For example, an HTTP 400 registration failure can report:
`Product already registered, but no contract associated with request.`

## Error handling and password protection

Protect credentials with Ansible Vault. Review results for account details before sharing them.

### Asset Management access

Asset requests use the `assetmanagement` OAuth client ID and the registration V3
URL prefix. These values differ intentionally. The default client IDs can be
overridden with `forticloud_client_id` from your credential file.
[Fortinet OAuth service IDs](https://docs.fortinet.com/document/forticloud/24.4.a/identity-access-management-iam/19322/accessing-fortiapis).

The supplied asset contracts require `account_id` on listing and registration
operations for Organization-scoped users. Local-scoped users may omit it.
Grant Read/ReadOnly permissions for inventory and details, and
ReadWrite/Admin permissions for mutations and license download.

The API may echo an OAuth `token` field in successful responses. The shared client
removes token fields and echoed registration codes, cloud keys, license keys and
license files recursively from returned results. License downloads retain
`result.licenseFile` so it can be saved. Their retrieval and file-writing tasks
use `no_log: true`.

Registration and maintenance tasks show status, serial numbers, API results and
failures. Passwords, access tokens and registration secrets are individually
marked `no_log` in module arguments. Account data and serial numbers remain
visible; use task-level `no_log: true` if those must also be hidden.

## Troubleshooting

If an operation is denied, check the token audience, account scope and permissions for the requested service.
