# Module reference

[Back to README](../README.md)

## Automation scope

Five resource modules use the `netauto.forticloud` prefix. Select product operations with `action` and other resource operations with `state`. All support check mode; reads still consume API calls.

## Connection and parameters

### How to use this reference

The API host is fixed; no hostname parameter is needed. Every module requires
API user credentials **or** an access token. Omit `validate_certs`: HTTPS
certificate verification is already enabled. Supply only fields supported by the selected operation; operation-specific
requirements are listed below.

Start with [Filters and usage examples](filters.md) for the distinction between
exact serial lookup, filtered inventory, account scope and OU name matching.
Products use `action`; other resources use `state`. Values such as `12345` and
serials containing `EXAMPLE` are placeholders, not deployment defaults.

Each example is a separate task you can copy into your own playbook, rather than
an instruction to run every operation in sequence. Use `register` to retain a
result and `ansible.builtin.debug` to display the documented result path.

| Module | Operation selector | Default | Where to read lookup results |
| --- | --- | --- | --- |
| `account` | `state` | `present` | `result.accounts`; `account_id` only for one match |
| `organization_unit` | `state` | `present` | `result.organizationUnits.orgUnits`; `unit_id` only for one match |
| `product` | `action` | `lookup` | `result.assetDetails` for one serial, `result.assets` for inventory |
| `contract` | `state` | `lookup` | `result.contracts` |
| `license` | `state` | `lookup` | `result.licenses`; download returns `result.licenseFile` |

Set `state: lookup` explicitly when reading accounts or OUs: their default is
`present`, which can create or change resources. A null returned ID means zero
or multiple matches, or creation simulated in check mode; do not pass it into a
subsequent write. Check mode authenticates and reads from the API.

### Connection parameters

| Parameter | Type | Default | Purpose |
| --- | --- | --- | --- |
| `forticloud_username` | str | `—` | API user ID from the downloaded credential file. |
| `forticloud_password` | str | `—` | API user password. Store in Ansible Vault. |
| `forticloud_access_token` | str | `—` | Existing OAuth bearer token. Mutually exclusive with username and password. |
| `forticloud_client_id` | str | `—` | OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules. |
| `validate_certs` | bool | `True` | Verify HTTPS server certificates. Default true; omit unless explicitly disabling it. |
| `timeout` | int | `30` | HTTP request timeout in seconds. Must be greater than zero. |

Supply an access token or both username and password. Passwords and access tokens
use `no_log`. API tokens must be valid for the target service.

## Modules and results

### account

#### Required and optional inputs

| State | Required input | Optional input / behavior |
| --- | --- | --- |
| `lookup` | `parent_id` or `account_id` | `company` exact filter; both IDs intersect |
| `present` | `account_id` or both `parent_id`, `company` | Reuse existing account; creation additionally requires first_name, last_name, address, city, account_state, country_id, postal_code, phone |
| `absent` | `account_id` | Remove/unlink that account |
| `move` | `destination_parent_id` and `account_id` or nonempty `account_ids` | Already in destination means unchanged |
| `common_data` | No resource filters | Return countries, states, industries and sizes |


Manage FortiCloud IAM accounts.

Supports check mode. Resource writes are skipped; authentication and lookup requests still run.

Creation uses an exact company match within parent_id. Duplicate matches require account_id. Existing account fields are not updated because the API has no update endpoint.

The service creates a generated email address. Deletion removes or unlinks the account as defined by the service.

| Parameter | Type | Required / default | Purpose |
| --- | --- | --- | --- |
| `account_id` | int | — | Account ID for lookup, reuse, deletion or moving one account. Required when state=absent. |
| `parent_id` | int | — | ID of the parent OU. |
| `first_name` | str | — | First name of the account holder. |
| `last_name` | str | — | Last name of the account holder. |
| `company` | str | — | Company name. |
| `title` | str | — | Account title. |
| `address` | str | — | Street address. |
| `city` | str | — | City. |
| `country_id` | int | — | Can be any countryID from response of 'getcommondata' endpoint. |
| `postal_code` | str | — | Postal code. |
| `phone` | str | — | Phone number. |
| `fax` | str | — | Fax number. |
| `industry_id` | int | — | Can be any industryID from response of 'getcommondata' endpoint. |
| `size_id` | int | — | Can be any sizeID from response of 'getcommondata' endpoint. |
| `is_government` | bool | — | Whether the account is a government account. |
| `account_state` | str | — | Can be any state from corresponding country in response of 'getcommondata' endpoint. If no state is listed there, then any string can be used. |
| `state` | str | present | Use present to create or reuse a resource, absent to delete it, and lookup to read matching resources. Use move to relocate accounts and common_data to read account reference data. Existing account fields cannot be edited by the supplied API. Choices: `present`, `absent`, `lookup`, `move`, `common_data`. |
| `account_ids` | list | — | Nonempty list of account IDs when state=move. Mutually exclusive with account_id. |
| `destination_parent_id` | int | — | Destination OU ID. Required when state=move. |

Creation requires parent, company and the documented address/contact fields if no
existing match is found. `account_state` maps to the address state; `state` selects
the operation. Lookup requires account_id or parent_id; filters intersect.
`company` is an optional exact lookup filter. Move requires destination_parent_id
and either account_id or a nonempty account_ids list. Deletion requires account_id.

```yaml
- name: Create or reuse a customer account
  netauto.forticloud.account:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    parent_id: 123
    company: Customer Ltd.
    first_name: Master
    last_name: User
    address: Example Street 1
    city: Zurich
    state: present
    country_id: 756
    postal_code: '8000'
    phone: +41 441234567
    account_state: ZH

- name: Look up accounts in an OU
  netauto.forticloud.account:
    forticloud_access_token: '{{ iam_access_token }}'
    parent_id: 123
    state: lookup

- name: Move selected accounts
  netauto.forticloud.account:
    forticloud_access_token: '{{ iam_access_token }}'
    account_ids:
    - 12345
    destination_parent_id: 150
    state: move

- name: Read account reference data
  netauto.forticloud.account:
    forticloud_access_token: '{{ iam_access_token }}'
    state: common_data

- name: Delete or unlink one account
  netauto.forticloud.account:
    forticloud_access_token: '{{ iam_access_token }}'
    account_id: 12345
    state: absent
```

Returns:

- `result` (dict, always): Operation response. Lookup contains filtered resources; empty when a write is unnecessary or skipped in check mode.
- `account_id` (int, when state is present, absent or lookup): Matching account ID. Null for zero or multiple lookup matches and simulated creation.
- `account_ids` (list, when state=move): Account IDs requiring a move.

### contract

#### Required and optional inputs

| State | Required input | Optional filters |
| --- | --- | --- |
| `lookup` | account_id for Organization scope; none for Local scope | contract_number, contract_sku, registration_status |


Read contracts by contract number, SKU, account or registration status. The supplied contract API has no mutation endpoints.

Supports check mode. Read operations still run; resource writes are skipped.

| Parameter | Type | Required / default | Purpose |
| --- | --- | --- | --- |
| `state` | str | lookup | Operation to perform. Choices: `lookup`. |
| `contract_number` | str | — | Optional contract number filter. |
| `contract_sku` | str | — | Optional contract SKU filter. |
| `account_id` | int | — | Asset account ID. Required by the service for Organization-scoped API users; optional with Local scope. |
| `registration_status` | str | — | Registration status filter for lookup. Choices: `Registered`, `Pending`. |

See [Asset management](asset_management.md) for validation rules, permissions,
nullable fields, registration behavior and playbook examples.

```yaml
- name: List registered contracts for an account
  netauto.forticloud.contract:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    account_id: 12345
    registration_status: Registered
```

Returns:

- `result` (dict, always): API response containing result.contracts, with echoed secret fields removed. Read-only; changed is always false.

### license

#### Required and optional inputs

| State | Required input | Optional input |
| --- | --- | --- |
| `lookup` | account_id for Organization scope; none for Local scope | license_number, license_sku, registration_status |
| `register` | license_registration_code; account_id for Organization scope | serial_number, description, additional_info, is_government |
| `download` | serial_number | No inventory filters; returns licenseFile |

Parameters for other license states are rejected. For example, `serial_number`
is not a license lookup filter; use `product` with `action: lookup` for a known serial.


Registration always submits the supplied registration code. The API does not expose a reliable registration-code lookup; repeated registration is not guaranteed idempotent.

Download returns the licenseFile string unchanged; use task-level no_log for download and file-writing tasks. Other results omit echoed secret fields and can be displayed.

Supports check mode. Read operations still run; resource writes are skipped.

| Parameter | Type | Required / default | Purpose |
| --- | --- | --- | --- |
| `state` | str | lookup | Operation to perform. Choices: `lookup`, `register`, `download`. |
| `account_id` | int | — | Asset account ID. Required by the service for Organization-scoped API users; optional with Local scope. |
| `license_number` | str | — | License number filter for lookup. |
| `license_sku` | str | — | License SKU filter for lookup. |
| `registration_status` | str | — | Registration status filter for lookup. Choices: `Registered`, `Pending`. |
| `serial_number` | str | — | Required for download; optional target product for registration. |
| `license_registration_code` | str | — | License activation code. Required for register. |
| `description` | str | — | New virtual product description for registration. |
| `additional_info` | str | — | Extra registration information such as system ID or IP address. |
| `is_government` | bool | — | Whether the registered product is for government use. |

See [Asset management](asset_management.md) for validation rules, permissions,
nullable fields, registration behavior and playbook examples.

```yaml
- name: List licenses for an account
  netauto.forticloud.license:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    account_id: 12345

- name: Register a license code
  netauto.forticloud.license:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: register
    account_id: 12345
    license_registration_code: '{{ license_registration_code }}'

- name: Download a VM license file
  netauto.forticloud.license:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: download
    serial_number: FGVMEXAMPLE12345
  no_log: true
```

Returns:

- `result` (dict, always): API response with echoed secret fields removed. Download preserves result.licenseFile unchanged; registration returns an empty dict in check mode.

### organization_unit

#### Required and optional inputs

| State | Required input | Optional input / behavior |
| --- | --- | --- |
| `lookup` | None | parent_id, unit_id, name, name_match and case_sensitive narrow results |
| `present` | name and unit_id or parent_id | Creates by name/parent or edits by ID; description optional |
| `absent` | unit_id or both parent_id and name | Service rejects nonempty OUs |


Manage FortiCloud organizational units.

Supports check mode. Resource writes are skipped; authentication and lookup requests still run.

Name-based writes identify an OU by exact name and parent_id. Deletion of nonempty units is rejected by the service.

Lookup supports exact, contains, startswith and endswith name matching. Multiple matches return a list and unit_id=null.

| Parameter | Type | Required / default | Purpose |
| --- | --- | --- | --- |
| `state` | str | present | Use present to create or reuse a resource, absent to delete it, and lookup to read matching resources. For present, an existing OU is updated when name or description differs. OU moves are not supported by the supplied API. Choices: `present`, `absent`, `lookup`. |
| `unit_id` | int | — | Existing OU ID. Use for renaming or deletion by ID. |
| `parent_id` | int | — | Parent OU ID for creation, exact resource matching or optional lookup filtering. |
| `name` | str | — | Exact OU name for writes. Optional literal name filter for lookup, interpreted by name_match. |
| `description` | str | — | OU description. Omit to preserve an existing description. |
| `name_match` | str | exact | Literal name comparison for lookup only. All filtering happens locally. Choices: `exact`, `contains`, `startswith`, `endswith`. |
| `case_sensitive` | bool | True | Whether lookup name matching distinguishes case. Writes always use exact case-sensitive names. |

Writes require unit_id or exact name and parent_id; present also requires name.
Lookup allows all filters to be omitted. Name matching is local; unit_id and parent
filters intersect. Only a unique match sets unit_id. See [name lookup](organization_lookup.md).

```yaml
- name: Create or update a customer OU
  netauto.forticloud.organization_unit:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    parent_id: 123
    name: Customer OU
    description: Managed by Ansible
    state: present

- name: Rename and describe an existing OU
  netauto.forticloud.organization_unit:
    forticloud_access_token: '{{ organization_access_token }}'
    unit_id: 222
    name: Renamed OU
    description: Updated description
    state: present

- name: List accessible OUs
  netauto.forticloud.organization_unit:
    forticloud_access_token: '{{ organization_access_token }}'
    state: lookup

- name: Delete an empty OU
  netauto.forticloud.organization_unit:
    forticloud_access_token: '{{ organization_access_token }}'
    unit_id: 222
    state: absent

- name: Look up OUs by exact name
  netauto.forticloud.organization_unit:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    name: Customer
    name_match: exact
    case_sensitive: false

- name: Find OUs whose names contain Customer
  netauto.forticloud.organization_unit:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    name: Customer
    name_match: contains
    case_sensitive: false
```

Returns:

- `result` (dict, always): Operation response. Lookup contains filtered resources; empty when a write is unnecessary or skipped in check mode.
- `unit_id` (int, always): Matching OU ID. Null for zero or multiple lookup matches and simulated creation.

### product

#### Required and optional inputs

| Action | Required input | Optional input |
| --- | --- | --- |
| `lookup` (exact) | serial_number | account_id verifies ownership |
| `lookup` (inventory) | serial_pattern or expire_before; account_id for Organization scope | product_model, registration_status; both search filters can be combined |
| `register` | registration_units (1–10); account_id for Organization scope | locations and optional registration-unit fields |
| `modify` | serial_number and description, location or clear_location | Supply one or both fields; omitted fields preserved |
| `decommission` | nonempty serial_numbers | Already decommissioned means unchanged |


Select an operation with `action`. The product module no longer uses `state`.

| Action | Purpose |
| --- | --- |
| `lookup` | Read one exact serial in full, or search with serial_pattern/expire_before |
| `register` | Register a batch of 1–10 products |
| `modify` | Change description and/or physical location |
| `decommission` | Mark products out of service |

Use `serial_number` for one exact lookup (`result.assetDetails`). Use
`serial_pattern` or `expire_before` for a list search (`result.assets`).
`details` is integrated into lookup. The supported actions are `lookup`,
`register`, `modify` and `decommission`.

Lookup by exact serial_number returns full product details. Lookup by serial_pattern or expire_before lists entitled products.

Modify reconciles only the supplied description and/or location.

Registration always submits a batch of 1–10 units and is not guaranteed idempotent. Decommissioning is explicit; the API has no product deletion endpoint.

Supports check mode. Reads still run; writes are skipped. Multi-field modifications use separate API calls and have no rollback.

| Parameter | Type | Required / default | Purpose |
| --- | --- | --- | --- |
| `serial_number` | str | — | Exact product serial number for lookup or modify. |
| `serial_numbers` | list | — | Nonempty serial number list for decommission. |
| `expire_before` | str | — | ISO 8601 cutoff for entitlement expiry. Required for inventory when serial_pattern is omitted. Returns only products with matching entitlements; not an unfiltered asset list. |
| `product_model` | str | — | Optional product model lookup filter. |
| `registration_status` | str | — | Registration status filter for lookup. Choices: `Registered`, `Pending`. |
| `account_id` | int | — | Target FortiCloud account ID, not an Organization or OU ID. Required by the API for Organization-scoped inventory and registration. Optional with Local scope; exact lookup uses it as an optional ownership check. |
| `registration_units` | list | — | Product registration batch containing between 1 and 10 units. |
| `registration_units[].serial_number` | str | Required | Product serial number. |
| `registration_units[].folder_id` | int | — | Optional asset folder ID. |
| `registration_units[].contract_number` | str | — | Optional contract to register with the product. |
| `registration_units[].description` | str | — | Description assigned during registration. |
| `registration_units[].asset_group_ids` | str | — | Asset group IDs encoded as a JSON array string, as required by the API. |
| `registration_units[].replaced_serial_number` | str | — | Replaced product serial number for RMA. |
| `registration_units[].additional_info` | str | — | Extra product registration information. |
| `registration_units[].cloud_key` | str | — | Product cloud registration key. |
| `registration_units[].is_government` | bool | — | Whether the product is for government use. |
| `registration_units[].location` | dict | — | Location reference into the locations array. |
| `registration_units[].location.ref` | str | Required | Reference such as #/locations/0. |
| `locations` | list | — | Locations referenced by registration units. |
| `locations[].company` | str | — | Location company. |
| `locations[].address` | str | — | Street address. |
| `locations[].city` | str | — | City. |
| `locations[].state_or_province` | str | — | State or province; some countries require a standard two-letter abbreviation. |
| `locations[].country_code` | str | — | ISO 3166-1 alpha-2 country code. |
| `locations[].postal_code` | str | — | Postal code. |
| `locations[].email` | str | — | Location email. |
| `locations[].phone` | str | — | Phone in +<country code> <number> format. |
| `locations[].fax` | str | — | Fax in +<country code> <number> format. |
| `description` | str | — | Desired description for modify. Omit to preserve it; empty string clears it. |
| `location` | dict | — | Desired physical location for modify. Omit to preserve it; use clear_location to remove it. |
| `location.company` | str | — | Location company. |
| `location.address` | str | — | Street address. |
| `location.city` | str | — | City. |
| `location.state_or_province` | str | — | State or province; some countries require a standard two-letter abbreviation. |
| `location.country_code` | str | — | ISO 3166-1 alpha-2 country code. |
| `location.postal_code` | str | — | Postal code. |
| `location.email` | str | — | Location email. |
| `location.phone` | str | — | Phone in +<country code> <number> format. |
| `location.fax` | str | — | Fax in +<country code> <number> format. |
| `clear_location` | bool | False | Explicitly remove the current product location when action=modify. |
| `action` | str | lookup | lookup reads one exact serial_number in full, or searches entitled products using serial_pattern or expire_before. register registers a batch. modify changes description and/or physical location. decommission marks products out of service. Choices: `lookup`, `register`, `modify`, `decommission`. |
| `serial_pattern` | str | — | Product inventory search filter. At least one of serial_pattern or expire_before is required when serial_number is omitted. Optional with expire_before. |

#### Independent examples

Choose the task for the required action. These examples are alternatives.

```yaml
- name: Read full information for one product
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    serial_number: FGTEXAMPLE12345

- name: Find products by a serial search pattern
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    serial_pattern: FGT
    account_id: 12345

- name: Read products with entitlements expiring before a cutoff
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: lookup
    account_id: 12345
    expire_before: '2027-01-01T00:00:00Z'
  register: product_inventory

- name: Show returned products
  ansible.builtin.debug:
    var: product_inventory.result.assets

- name: Register a new product
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: register
    account_id: 12345
    registration_units:
    - serial_number: FGTEXAMPLE12345
      description: Customer firewall

- name: Update a product description and physical location
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: modify
    serial_number: FGTEXAMPLE12345
    description: Customer firewall
    location:
      city: Zurich
      country_code: CH

- name: Decommission products
  netauto.forticloud.product:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    action: decommission
    serial_numbers:
    - FGTEXAMPLE12345
```

Returns:

- `result` (dict, always): API response with echoed secret fields removed. Lookup returns assetDetails or assets; modify returns responses keyed by changed field. Empty for skipped or unnecessary writes.
- `serial_numbers` (list, for decommission): Serials requiring the selected batch mutation.
- `modified_fields` (list, for modify): Fields changed or planned for modification.

See [Asset management](asset_management.md) for permissions, quotas and
registration outcomes.

## Check mode and limitations

### API coverage

| Module | Endpoints |
| --- | --- |
| `account` | IAM V1 accounts/list, create, move, delete, getcommondata |
| `organization_unit` | Organization V1 units/list, create, update, delete |
| `contract` | Registration V3 contracts/list |
| `license` | Registration V3 licenses/list, register, download |
| `product` | Registration V3 products/list, details, register, description, location, decommission |

The supplied API has no account-edit or OU-move endpoint. No product-delete
endpoint is provided; decommission is a separate explicit operation.

### Product registration outcomes

Product registration rejects batches exceeding 10 units before authentication.
Status 0 is completed processing; returned messages must still be reviewed.
Status 1 is partial fulfillment: the module fails with `changed: true` and keeps
`result` so registered units remain visible. Status 2 means none were registered:
the module fails with `changed: false` and preserves `result`. No automatic
retry is attempted. See [Asset management](asset_management.md#registration-outcomes-and-limits).
