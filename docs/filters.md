# Filters and usage examples

[Back to README](../README.md)

## Connection settings for every module

Choose **one** authentication method: API user credentials
(`forticloud_username` and `forticloud_password`) or `forticloud_access_token`.
Tokens must belong to the service being called. Each example below uses API
credentials so the correct service token is obtained automatically.

The API host is fixed. Certificate validation is on by default; omit
`validate_certs`. `forticloud_client_id` and `timeout` are optional overrides.
Store credentials in Ansible Vault. See [authentication](authentication.md).

## Required inputs versus optional filters

| Module / operation | Required input | Optional filters / fields |
| --- | --- | --- |
| `product`, `action: lookup`, exact product | `serial_number` | `account_id` checks ownership |
| `product`, `action: lookup`, inventory | At least one of `serial_pattern`, `expire_before`; **also `account_id` for Organization scope** | `product_model`, `registration_status`; both search filters can be combined |
| `contract`, `state: lookup` | `account_id` for Organization scope; none for Local scope | `contract_number`, `contract_sku`, `registration_status` |
| `license`, `state: lookup` | `account_id` for Organization scope; none for Local scope | `license_number`, `license_sku`, `registration_status` |
| `account`, `state: lookup` | At least one of `parent_id`, `account_id` | `company` is an exact local filter; both IDs intersect |
| `organization_unit`, `state: lookup` | None | `parent_id`, `unit_id`, `name`, `name_match`, `case_sensitive` |

`account_id` means the FortiCloud **account ID**, not an Organization ID, OU ID
or asset folder ID. An Organization-scoped user can have access to several
accounts; the inventory call still needs the target account. All IDs below are
illustrative and must be replaced. Missing the required account ID can cause an
HTTP 400 response. The modules cannot infer your API user's scope.

## Product lookup: one known product

`serial_number` means one exact serial. The module reads full details, including
location, licenses and entitlements, into `result.assetDetails`. This lookup does
not require the product to match an entitlement-expiry filter.

```yaml
- name: Read the full information for one known product
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    serial_number: FGTEXAMPLE12345
  register: product_details

- name: Show the exact product
  ansible.builtin.debug:
    var: product_details.result.assetDetails
```

Optionally supply `account_id` to verify ownership. Do not combine exact
`serial_number` with `serial_pattern`, `expire_before`, `product_model` or
`registration_status`; those select a list search instead.

## Product inventory: serial filter

`serial_pattern` is passed to the API as its serial-number search filter.
Matching syntax is defined by the service; no client-side wildcard expansion
is performed. For an exact serial with a list-shaped result, supply the complete
serial as the pattern.

```yaml
- name: Find entitled products using a serial filter
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    account_id: 12345
    serial_pattern: FGTEXAMPLE12345
  register: product_inventory

- name: Show the products returned by the search
  ansible.builtin.debug:
    var: product_inventory.result.assets
```

The result is `result.assets`, a list. Product inventory returns products with
entitlements; it is not an unrestricted list of every registered asset.

## Product inventory: expiry cutoff

Use `expire_before` for products whose entitlements expire before the specified
ISO 8601 cutoff. This date is a filter, not a token expiry or runtime setting.
It does not mean all products. Use a cutoff appropriate for your query.

```yaml
- name: Find entitlement expirations before a cutoff
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    account_id: 12345
    expire_before: '2027-01-01T00:00:00Z'
  register: expiring_products
```

`serial_pattern` and `expire_before` are alternatives; either is sufficient.
If both are supplied, the API applies both filters. `product_model` and
`registration_status` further restrict the query and cannot replace the
required serial or expiry filter. Registration status accepts `Registered` or
`Pending`; omission leaves the API default in effect.

```yaml
- name: Narrow an expiry query with optional filters
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    account_id: 12345
    expire_before: '2027-01-01T00:00:00Z'
    product_model: FortiGate 90D
    registration_status: Registered
```

## Contract and license inventory

For Organization scope, provide `account_id` even when a number or SKU filter is
set. For Local scope it may be omitted. Contract and license lookups have no
serial-pattern or expiry-filter requirement.

```yaml
- name: Read registered contracts for one account
  netauto.forticloud.contract:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    account_id: 12345
    state: lookup
    registration_status: Registered
  register: contracts

- name: Read licenses for one account
  netauto.forticloud.license:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    account_id: 12345
    state: lookup
  register: licenses
```

Read `contracts.result.contracts` and `licenses.result.licenses`.
Optional contract filters are `contract_number` and `contract_sku`; optional
license filters are `license_number` and `license_sku`. Both modules accept
`registration_status` for lookup. Account scope is established by the API user,
not by the module name or these filters.

## IAM account lookup

`parent_id` is an accessible Organization/OU node. Use it to list its accounts.
`account_id` selects an account; providing both IDs intersects the filters.
`company` restricts the returned accounts to an exact company name.

```yaml
- name: Find a customer account by company in an OU
  netauto.forticloud.account:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    parent_id: 123
    company: Customer Ltd.
  register: customer_accounts
```

The matches are in `customer_accounts.result.accounts`. `account_id` is set in
the module result only when exactly one account matches.

## Organization-unit name lookup

All lookup filters are optional. Omitting them lists all OUs visible to the API
user. `parent_id` narrows the API query. `name` is filtered locally using
`name_match` (`exact`, `contains`, `startswith`, `endswith`). Default matching
is exact and case-sensitive. Set `case_sensitive: false` for a case-insensitive
comparison. `unit_id` intersects with the other filters.

```yaml
- name: Find OUs containing a customer name
  netauto.forticloud.organization_unit:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    name: customer
    name_match: contains
    case_sensitive: false
  register: customer_units
```

The matches are in `customer_units.result.organizationUnits.orgUnits`.
`unit_id` is returned only for one unique match. Validate that an ID is not null
before using it in a later write task. Broad name matching is for lookup only.

## Ready-to-run inventory playbook

Edit the inline `vars:` block in
[asset_inventory.yml](../playbooks/asset_inventory.yml). Replace credentials and
the account ID, then select the intended serial or date filter. Optional filter
examples are commented next to the required values.

```sh
ansible-playbook playbooks/asset_inventory.yml \
  --ask-vault-pass
```

The playbook checks required inputs before calling the API, prints inventory
counts, and prints product records when `forticloud_show_products: true`.
`forticloud_scope` defaults to `organization` for this example playbook.
For Local scope, set `forticloud_scope: local`; this is not a module parameter.
The inline playbook variable `forticloud_asset_account_id` maps to module `account_id`.
See [Module reference](modules.md) for write operations and required fields.
