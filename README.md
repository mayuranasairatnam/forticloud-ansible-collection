# FortiCloud Ansible Collection

[<img src="docs/assets/octicons/download-16.svg" width="16" height="16" alt=""> Download Collection](https://github.com/mayuranasairatnam/forticloud-ansible-collection/releases/latest) · [<img src="docs/assets/octicons/book-16.svg" width="16" height="16" alt=""> Installation](#installation)

[<img src="docs/assets/octicons/bug-16.svg" width="16" height="16" alt=""> Report a Bug](https://github.com/mayuranasairatnam/forticloud-ansible-collection/issues/new?title=Bug%3A%20) · [<img src="docs/assets/octicons/light-bulb-16.svg" width="16" height="16" alt=""> Request a Feature](https://github.com/mayuranasairatnam/forticloud-ansible-collection/issues/new?title=Feature%3A%20) · [<img src="docs/assets/octicons/git-pull-request-16.svg" width="16" height="16" alt=""> Contribute](CONTRIBUTING.md)

---

Author: **Mayuran Asairatnam** · Collection: **netauto.forticloud**

Automate FortiCloud organization and asset management with Ansible.
Manage organizational units, IAM accounts, products, contracts and licenses
using five modules, with eight example playbooks to help you get started.

## Automation scope

All module names use the `netauto.forticloud` prefix.

| Module | Purpose | Check mode |
| --- | --- | --- |
| `account` | Create, look up, move or remove accounts and read reference data | Yes |
| `organization_unit` | Create, edit, look up or remove empty organizational units | Yes |
| `contract` | Look up asset contracts by number, SKU, account or status | Yes |
| `license` | Look up, register or download asset licenses | Yes |
| `product` | Register, inspect, update or decommission products | Yes |

Organization unit and account creation reuse existing resources. Product and
license registration can repeat API writes; full onboarding dry runs stop after
OU planning. OU name lookup supports exact, contains, startswith and endswith
matching. The product module selects actions with `action: lookup|register|modify|decommission`.
See [filters and examples](docs/filters.md) for required inputs, and the
[module reference](docs/modules.md) for all operations and limitations.

Device registration requires the device's **FortiCloud Key** when the account's
Cloud Key requirement is enabled. Supply it as
`registration_units[].cloud_key` with `product` and `action: register`.
Omit it only if Fortinet has explicitly disabled this requirement for the
registration account. The collection does not disable or bypass this requirement.

### Limits and quotas

- Maximum 100 calls per minute
- Maximum 3000 calls per hour
- Maximum 10 errors per hour
- Maximum number of units per batch registration is 10
- Maximum number of errors allowed per batch registration is 5

For device/product registration, batches exceeding 10 units are rejected locally.
Coordinate
calls and errors across all playbook runs and API clients, including lookups
before writes. The collection does not split registration batches or enforce
shared quotas automatically. Partial registrations fail with `changed: true` and
preserve the API result; failed mutations are not automatically retried.

## Authentication methods

The API host is fixed; no hostname parameter is required. TLS verification is
enabled by default; omit `validate_certs` unless you need to set it to false. Authentication accepts API user credentials or an
existing OAuth bearer token; each module obtains a token automatically when
credentials are supplied and closes its HTTP session after use. OAuth client IDs
default to `organization`, `iam` or `assetmanagement` for the corresponding API.
See [authentication](docs/authentication.md) for permissions and token handling.

## Installation

1. Download a collection `.tar.gz` from [Latest release](https://github.com/mayuranasairatnam/forticloud-ansible-collection/releases/latest), or build with `ansible-galaxy collection build --output-path dist`.
2. Install it with `ansible-galaxy collection install netauto-forticloud-VERSION.tar.gz`.
3. Install `requests` on the host executing the modules.
4. Copy the chosen example playbook, edit its inline `vars:` block and store credentials and registration codes in Ansible Vault.
5. Run the required [onboarding](docs/onboarding.md), [offboarding](docs/offboarding.md), [organization lookup](docs/organization_lookup.md) or [asset management](docs/asset_management.md) playbook.

See [Installation and configuration](docs/installation.md) for setup instructions.

## Playbooks

| Playbook | Purpose |
| --- | --- |
| [asset_inventory.yml](playbooks/asset_inventory.yml) | List products, contracts and licenses. |
| [license_download.yml](playbooks/license_download.yml) | Download a FortiCloud VM license file. |
| [license_registration.yml](playbooks/license_registration.yml) | Register a FortiCloud license. |
| [organization_lookup.yml](playbooks/organization_lookup.yml) | Find FortiCloud organizational units by name. |
| [organization_offboarding.yml](playbooks/organization_offboarding.yml) | Remove a customer account and its empty OU. |
| [organization_onboarding.yml](playbooks/organization_onboarding.yml) | Create or reuse a customer OU and account. |
| [product_maintenance.yml](playbooks/product_maintenance.yml) | Inspect or maintain FortiCloud products. |
| [product_registration.yml](playbooks/product_registration.yml) | Register products. |

## Compatibility and validation

The unit tests simulate Organization, IAM and Asset Management responses. Verify permissions and account scope before registering products or modifying accounts. See [Development, tests and releases](docs/development.md).

## Tested environments

| Component | Validation scope |
| --- | --- |
| FortiCloud API | Simulated API responses. No live service version is documented. |

## Documentation

| Guide | Contents |
| --- | --- |
| [Installation](docs/installation.md) | Requirements, package installation, variables and CLI |
| [Authentication and API access](docs/authentication.md) | API users, OAuth tokens, TLS, connection settings and errors |
| [Module reference](docs/modules.md) | Modules, parameters, results, check mode and operation behavior |
| [Filters and usage examples](docs/filters.md) | Required inputs, optional filters, scope and returned product records |
| [Customer onboarding](docs/onboarding.md) | Organization unit and IAM account provisioning |
| [Customer offboarding](docs/offboarding.md) | Account removal and empty-OU cleanup |
| [Organization lookup](docs/organization_lookup.md) | Exact and partial name matching, case handling and returned IDs |
| [Asset management](docs/asset_management.md) | Inventory, device registration, product maintenance and license files |
| [Development](docs/development.md) | Source layout, offline tests, collection validation and boundaries |
| [Releases](docs/releases.md) | Automatic versions, GitHub release assets and retry handling |

## Contributing and license

This project is independently developed and maintained. It is not affiliated with, sponsored by, or endorsed by the vendors of the products it integrates with.

See the [Contributing Guidelines](CONTRIBUTING.md) and [Code of Conduct](CODE_OF_CONDUCT.md).

Licensed under [GPL-2.0-or-later](LICENSE). Copyright (C) 2026 Mayuran Asairatnam. The collection archive includes the license text. Device and service subscriptions are separate. This software is provided without warranty.

[GitHub Octicons](https://github.com/primer/octicons) are licensed under [MIT](docs/assets/octicons/LICENSE).
