#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Look up FortiCloud asset contracts.

input:
- forticloud_username (str): API user ID from the downloaded credential file.
- forticloud_password (str): API user password. Store in Ansible Vault.
- forticloud_access_token (str): Existing OAuth bearer token. Mutually exclusive with username and password.
- forticloud_client_id (str): OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules.
- validate_certs (bool): Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
- timeout (int): HTTP request timeout in seconds. Must be greater than zero.
- state (str): Operation to perform. Choices: lookup.
- contract_number (str): Optional contract number filter.
- contract_sku (str): Optional contract SKU filter.
- account_id (int): Asset account ID. Required by the service for Organization-scoped API users; optional with Local scope.
- registration_status (str): Registration status filter for lookup.

output:
- changed (bool): Whether resources changed or would change in check mode
- result (dict): API response containing result.contracts, with echoed secret fields removed. Read-only; changed is always false.
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.forticloud.plugins.module_utils.client import (
    AssetManagementClient,
    authenticate,
    common_argument_spec,
    connection_options,
    fail_request,
)
import requests

DOCUMENTATION = r"""
module: contract
short_description: Look up FortiCloud asset contracts
description:
- Read contracts by contract number, SKU, account or registration status. The supplied contract
  API has no mutation endpoints.
- Supports check mode. Read operations still run; resource writes are skipped.
version_added: 1.0.0
options:
  state:
    type: str
    description:
    - Operation to perform.
    choices:
    - lookup
    default: lookup
  contract_number:
    type: str
    description:
    - Optional contract number filter.
  contract_sku:
    type: str
    description:
    - Optional contract SKU filter.
  account_id:
    type: int
    description:
    - Asset account ID. Required by the service for Organization-scoped API users; optional
      with Local scope.
  registration_status:
    type: str
    description:
    - Registration status filter for lookup.
    choices:
    - Registered
    - Pending
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.forticloud.connection
notes:
- For Organization-scoped API users, account_id is required by the API even if contract_number
  or contract_sku is supplied. Use the target account ID, not an OU ID.
- For Local scope, account_id is optional. contract_number, contract_sku and registration_status
  are optional lookup filters.
- Read matches from result.contracts. The API host is fixed and TLS verification defaults to
  true.
"""


EXAMPLES = r"""

- name: List registered contracts for an account
  netauto.forticloud.contract:
    forticloud_username: '{{ forticloud_username }}'
    forticloud_password: '{{ forticloud_password }}'
    state: lookup
    account_id: 12345
    registration_status: Registered
"""


RETURN = r"""
result:
  description: >-
    API response containing result.contracts, with echoed secret fields removed. Read-only; changed is always false.
  returned: always
  type: dict
"""


class FortiCloudOrg(AssetManagementClient):
    """
    Contract lookup through Asset Management V3.
    """

    def list_contracts(self, payload):
        data = self.post("contracts/list", payload)
        if not isinstance(data.get("contracts"), list):
            raise ValueError("contracts must be a list")
        return data


def validate_parameters(module):
    """
    Contract filters are optional for Local-scoped API users.
    """


def execute(module, client):
    fields = {
        "contract_number": "contractNumber",
        "contract_sku": "contractSKU",
        "account_id": "accountId",
        "registration_status": "status",
    }
    payload = {
        target: module.params[source]
        for source, target in fields.items()
        if module.params[source] is not None
    }
    return dict(changed=False, result=client.list_contracts(payload))


def main():
    """
    Run the Ansible module and close transport after each operation.
    """
    module_args = dict(
        **common_argument_spec(),
        **{
            "state": {"type": "str", "choices": ["lookup"], "default": "lookup"},
            "contract_number": {"type": "str"},
            "contract_sku": {"type": "str"},
            "account_id": {"type": "int"},
            "registration_status": {
                "type": "str",
                "choices": ["Registered", "Pending"],
            },
        },
    )
    module = AnsibleModule(argument_spec=module_args, supports_check_mode=True)
    validate_parameters(module)
    client = FortiCloudOrg(**connection_options(module))
    try:
        authenticate(client, module)
        result = execute(module, client)
    except (
        requests.exceptions.RequestException,
        KeyError,
        TypeError,
        ValueError,
    ) as error:
        fail_request(module, error)
    finally:
        client.logout()
    module.exit_json(**result)


if __name__ == "__main__":
    main()
