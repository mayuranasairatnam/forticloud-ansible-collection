# Development, tests and releases

[Back to README](../README.md)

The `netauto.forticloud` collection follows the FortiPortal collection's source,
documentation, test and release layout. Five Ansible modules implement the
supplied Organization V1, IAM V1 Accounts and Asset Management V3 contract,
license and product operations.

## Source layout, tests and reproducible package build

### Development setup

Use Python 3.12–3.14. CI checks all three with Ansible Core.

```sh
python3 -m venv .venv
source .venv/bin/activate
core_spec=$(awk -F"'" '/^requires_ansible:/ {print $2}' meta/runtime.yml)
python3 -m pip install "ansible-core${core_spec}" 'requests>=2.31.0,<3.0.0' \
  'pytest>=7.4' 'PyYAML>=6.0'
python3 -m pytest -q tests/unit
python3 tools/check_collection.py
```

### Source layout

```text
.
├── galaxy.yml                     # Collection metadata and version
├── meta/runtime.yml               # Ansible requirements and action groups
├── plugins/
│   ├── modules/                   # Five public modules
│   ├── module_utils/client.py      # Authentication and HTTP transport
│   └── doc_fragments/connection.py # Shared connection documentation
├── playbooks/                     # Eight example playbooks with inline variables
├── docs/                          # User and developer guides
├── tests/unit/                    # Unit and regression tests
└── tools/                         # Collection checks and release preparation
```

Use `ansible_collections.netauto.forticloud.plugins.module_utils` for imports.
Keep resource endpoints and payloads in their modules and shared authentication,
TLS and timeout handling in the client. Reserve module stdout for Ansible JSON.

### Tests and collection checks

| Check | Coverage |
| --- | --- |
| Authentication and transport | OAuth client selection, bearer tokens, secret handling, TLS, fixed API endpoints, timeouts, HTTP and application errors |
| Module behavior | OU matching modes, account operations, all asset endpoints, payload mappings, null values, state validation, idempotence, check mode and cleanup |
| Documentation | Argument types, choices, defaults, required fields and shared secret options |
| Release preparation | Version selection, tag reuse, retry recovery and newer main commits |
| `tools/check_collection.py` | Build/install archive, load all module documents and syntax-check all eight playbooks |

Unit tests use simulated API responses. Collection checks install into a temporary
directory. They never contact FortiCloud. No live API test has been performed;
validate with a permitted test organization before relying on production behavior.
The supplied IAM contract contains account operations; schema definitions for
IAM users or profiles do not imply callable endpoints. The asset contracts cover
contracts, licenses and products.

### Workflow behavior

All five modules support check mode. Authentication and reads still occur; writes
are skipped. OU and account creation reuses exact matches; product and license
registration always submits the supplied request. Account updates and OU moves
are unavailable. Select product operations with `action`; other resources use `state`.
The service enforces nonempty-OU deletion constraints.
No workflow-wide transaction, rollback, token cache or global rate limiter exists.
Respect [quotas](authentication.md#limits-and-quotas) across processes.

### Asset contracts and local setup

Asset Management V3 API specifications informed the payload mappings. Any local
`Asset Management V3 *.json` references are excluded from collection archives. The asset modules use a shared
`AssetManagementClient` with registration V3 routing and the `assetmanagement`
OAuth audience. Resource endpoints and argument mappings remain in their modules.

Registration codes, cloud keys and additional registration information are
marked `no_log`. Echoed secret fields are removed recursively from results;
license downloads preserve the file content and need task-level `no_log`. Tests simulate
all 10 supported asset endpoints, check nested payloads, explicit null clearing, batch
preflight and check mode. Tests do not contact the live service.

Python dependencies are declared directly in `.github/workflows/ci.yml` for
both validation and release jobs. The setup command above installs the same
runtime and test dependencies locally; there are no requirements files.

## CI and releases

```sh
ansible-galaxy collection build --output-path dist
```

The archive is `netauto-forticloud-VERSION.tar.gz`. The inherited CI workflow
runs Python/YAML/Ansible linting, tests and collection checks. Successful validation
on `main` prepares a versioned GitHub Release. See [Releases](releases.md) for
repository permissions, version selection and retries. Local validation does not
push or publish. Generated archives and virtual environments must stay untracked.

## Lint checks

The validation workflow runs Ruff on Python sources, yamllint on YAML files and Ansible Lint on the example playbooks. See `.github/workflows/ci.yml` at the repository root for the commands.
