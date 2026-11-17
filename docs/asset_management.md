# Asset management

[Back to README](../README.md)

The `contract`, `license` and `product` modules implement the three supplied
Asset Management V3 specifications at
`https://support.fortinet.com/ES/api/registration/v3/`. They share the
`assetmanagement` OAuth audience; see [authentication](authentication.md).
Organization-scoped users must supply an asset account ID where the API requires
it. Products select operations using `action`; account, OU, license and contract
modules retain their documented `state` parameter.

## Inventory

```sh
ansible-playbook playbooks/asset_inventory.yml \
  --ask-vault-pass
```

Configure `forticloud_asset_account_id` for Organization scope and either
`forticloud_serial_pattern` or `forticloud_expire_before` for product inventory.
`product` lookup returns only products with entitlements, not every registered
asset. Use `action: lookup` with an exact `serial_number` for full information,
including entitlements, licenses, location, folder and decommission status.
Contract and license lookups allow optional number, SKU and registration status
filters. ReadOnly/Read permissions are sufficient for inventory and details.

## Product registration

Use [product_registration.yml](../playbooks/product_registration.yml) with
`forticloud_registration_units`, an array of objects using snake_case keys:

```yaml
forticloud_asset_account_id: 12345
forticloud_registration_units:
  - serial_number: FGTEXAMPLE12345
    description: Customer firewall
    contract_number: REPLACE_WITH_CONTRACT_NUMBER
    cloud_key: "{{ vault_product_cloud_key }}"
    location:
      ref: '#/locations/0'
forticloud_locations:
  - city: Zurich
    country_code: CH
```

The module translates nested fields to the API's camelCase names. A location
reference must select an entry in `locations`. `asset_group_ids` is a string
containing a JSON array of integers, matching the supplied API contract.
Duplicate or empty registration serial numbers and batches exceeding 10 units
are rejected before authentication.

Registration is not guaranteed idempotent: the API has no reliable lookup by
registration code or of unregistered products. Every live `register` call sends
the requested batch and reports changed. Check mode validates arguments and skips
registration. There is no automatic retry or batch rollback.

## Product maintenance

[product_maintenance.yml](../playbooks/product_maintenance.yml) defaults to
`lookup`, a read-only action. Select `forticloud_product_action` explicitly for
writes and edit the inline variables in the
[product maintenance playbook](../playbooks/product_maintenance.yml).

| Action | Required input | Behavior |
| --- | --- | --- |
| `lookup` | `serial_number` **or** `serial_pattern` / `expire_before` | Read one exact product in full, or search entitled products |
| `register` | `registration_units` | Register a batch of 1–10 products |
| `modify` | `serial_number` and at least one of `description`, `location`, `clear_location: true` | Reconcile supplied fields; omitted fields stay unchanged |
| `decommission` | `serial_numbers` | Decommission products |

### Lookup and modification examples

```yaml
- name: Inspect one known product in full
  netauto.forticloud.product:
    forticloud_access_token: '{{ asset_access_token }}'
    action: lookup
    serial_number: FGTEXAMPLE12345

- name: Search entitled products
  netauto.forticloud.product:
    forticloud_access_token: '{{ asset_access_token }}'
    action: lookup
    serial_pattern: FGT
    account_id: 12345

- name: Update the description while preserving the current location
  netauto.forticloud.product:
    forticloud_access_token: '{{ asset_access_token }}'
    action: modify
    serial_number: FGTEXAMPLE12345
    description: Customer firewall
```

Exact lookup returns `result.assetDetails`; filtered searches return `result.assets`.
Do not combine an exact `serial_number` with list-search parameters. An optional
`account_id` on exact lookup verifies the returned product's owning account.

`modify` can change description and location together. It first compares current
details, then writes only changed fields. Each field uses a separate API call.
If a later write fails, earlier successful writes are reported with
`changed: true` and retained in `result`; there is no rollback. Check mode returns
`modified_fields` without writing anything.

Details are read before writes. Description, specified location fields and
decommission status are compared for repeatability.
Location comparisons ignore API-computed fields such as addressId. Partial
location inputs are sent as supplied; the service determines omitted-field
behavior. Use complete desired addresses when replacing a location.

Decommissioning deduplicates serial numbers and reads every product before any
write. Products already decommissioned are unchanged. The product module does
not move products between folders or transfer products between accounts.
An optional folder_id inside a registration unit assigns the folder during
initial registration only. There is no product deletion endpoint.

## License registration and download

[license_registration.yml](../playbooks/license_registration.yml) uses
`forticloud_license_registration_code` stored in Ansible Vault. A serial number
is optional: the API can create a virtual product when appropriate. Registration
always submits the requested code and is not guaranteed idempotent.

[license_download.yml](../playbooks/license_download.yml) requires a serial number
and `forticloud_license_destination`. It retrieves `result.licenseFile` and saves
that exact string with mode 0600. No base64 or other decoding is assumed by the
supplied contract. The parent directory must exist and be privately accessible.
Both registration and download require ReadWrite/Admin permissions per the API.

License download is read-only for the API. In check mode the API read still runs,
but the playbook skips writing the local license file. Only download and file
writing use task-level `no_log`. Registration and maintenance results remain
visible, including failures and per-product registration results. Secret inputs
are individually protected, and echoed secret fields are removed from API
results. Downloaded license content is preserved and must stay under `no_log`.

## Quotas and validation

Respect the documented [Limits and Quotas](authentication.md#limits-and-quotas),
including lookup calls before mutations. There is no cross-process rate limiter.
All modules support check mode, use finite request timeouts, verify TLS by
default and do not retry mutating calls. Offline tests validate contracts and
simulated workflows; no live FortiCloud validation has been performed.

## Registration outcomes and limits

The supplied [FNDN Asset Management introduction](https://fndn.fortinet.net/index.php?/fortiapi/55-asset-management-formerly-forticare-registration/648/)
specifies V3 for new development; V2 is retired. The collection uses only V3
for asset operations.

- Maximum 100 calls per minute
- Maximum 3000 calls per hour
- Maximum 10 errors per hour
- Maximum number of units per batch registration is 10
- Maximum number of errors allowed per batch registration is 5

The 10-unit limit is validated locally before OAuth or registration requests,
including in check mode. Split larger batches in your orchestration; the module
does not silently split or replay a registration. The service enforces request
and error quotas; counters cannot be coordinated across independent API clients
by this collection. The error quota applies to product registration as described
in the FNDN introduction.

| API status | Meaning | Module behavior |
| --- | --- | --- |
| `0` | Processing completed, potentially with error information | Return the result; review messages and unit details |
| `1` | Partially fulfilled registration | Fail with `changed: true` and preserve the API result |
| `2` | No products registered | Fail with `changed: false` and preserve the API result |
| `-10` | Per-minute request quota exceeded | Fail without retrying |
| `-11` | Per-hour request quota exceeded | Fail without retrying |
| `-12` | Another request using the token is still processing | Fail without retrying; coordinate token usage |
| `-30` | Registration error quota exceeded | Fail without retrying |
| `-1` | Invalid request, token or permissions | Fail without retrying |
| `-2` | Processing exception | Fail without retrying |

Only `products/register` interprets statuses 1 and 2 as registration outcomes;
other endpoints continue to require status 0. OAuth fields echoed in these
results are removed before returning or reporting failure. Inspect a partial
result before choosing which unsuccessful units to retry. Already registered
units must not be replayed automatically.

The introduction lists these license-registration product families: FGVM,
FACVM, FMVM, FLVMS, FSAVM, FWVM, FADVM and FEVM. The service determines whether
a specific serial or registration code is supported.
