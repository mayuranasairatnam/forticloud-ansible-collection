#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Look up, register and download FortiCloud asset licenses.

input:
- forticloud_username (str): API user ID from the downloaded credential file.
- forticloud_password (str): API user password. Store in Ansible Vault.
- forticloud_access_token (str): Existing OAuth bearer token. Mutually exclusive with username and password.
- forticloud_client_id (str): OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules.
- validate_certs (bool): Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
- timeout (int): HTTP request timeout in seconds. Must be greater than zero.
- state (str): Operation to perform. Choices: lookup, register, download.
- account_id (int): Asset account ID. Required by the service for Organization-scoped API users; optional with Local scope.
- license_number (str): License number filter for lookup.
- license_sku (str): License SKU filter for lookup.
- registration_status (str): Registration status filter for lookup.
- serial_number (str): Required for download; optional target product for registration.
- license_registration_code (str): License activation code. Required for register.
- description (str): New virtual product description for registration.
- additional_info (str): Extra registration information such as system ID or IP address.
- is_government (bool): Whether the registered product is for government use.

output:
- changed (bool): Whether resources changed or would change in check mode
- result (dict): API response with echoed secret fields removed. Download preserves result.licenseFile unchanged; registration returns an empty dict in check mode.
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
module: license
short_description: Look up, register and download FortiCloud asset licenses
description:
- Registration always submits the supplied registration code. The API does not expose a reliable
  registration-code lookup; repeated registration is not guaranteed idempotent.
- Download returns the licenseFile string unchanged; use task-level no_log for download and
  file-writing tasks. Other results omit echoed secret fields and can be displayed.
- Supports check mode. Read operations still run; resource writes are skipped.
version_added: 1.0.0
options:
  state:
    type: str
    description:
    - Operation to perform.
    choices:
    - lookup
    - register
    - download
    default: lookup
  account_id:
    type: int
    description:
    - Asset account ID. Required by the service for Organization-scoped API users; optional
      with Local scope.
  license_number:
    type: str
    description:
    - License number filter for lookup.
  license_sku:
    type: str
    description:
    - License SKU filter for lookup.
  registration_status:
    type: str
    description:
    - Registration status filter for lookup.
    choices:
    - Registered
    - Pending
  serial_number:
    type: str
    description:
    - Required for download; optional target product for registration.
  license_registration_code:
    type: str
    description:
    - License activation code. Required for register.
  description:
    type: str
    description:
    - New virtual product description for registration.
  additional_info:
    type: str
    description:
    - Extra registration information such as system ID or IP address.
  is_government:
    type: bool
    description:
    - Whether the registered product is for government use.
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.forticloud.connection
notes:
- For Organization scope, account_id is required on lookup and register. For Local scope it
  is optional. Account IDs are not Organization or OU IDs.
- lookup filters license_number, license_sku and registration_status are optional. No serial
  or date filter is required to list licenses. Read matches from result.licenses.
- register requires license_registration_code; serial_number is optional. download requires
  serial_number and returns the unchanged licenseFile string.
- Parameters belonging to other states are rejected. serial_number is not a lookup filter;
  use the product module for exact product details.
- The API host is fixed and TLS verification defaults to true. Omit validate_certs during normal
  use.
"""


EXAMPLES = r"""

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
"""


RETURN = r"""
result:
  description: >-
    API response with echoed secret fields removed. Download preserves result.licenseFile unchanged; registration returns an empty dict in check mode.
  returned: always
  type: dict
"""


class FortiCloudOrg(AssetManagementClient):
    """
    License operations through Asset Management V3.
    """

    def list_licenses(self, payload):
        data = self.post("licenses/list", payload)
        if not isinstance(data.get("licenses"), list):
            raise ValueError("licenses must be a list")
        return data

    def register_license(self, payload):
        return self.post("licenses/register", payload)

    def download_license(self, serial_number):
        data = self.post("licenses/download", {"serialNumber": serial_number})
        if not isinstance(data.get("licenseFile"), str):
            raise ValueError("licenseFile must be a string")
        return data


def validate_parameters(module):
    p = module.params
    fields = {
        "lookup": {
            "account_id",
            "license_number",
            "license_sku",
            "registration_status",
        },
        "register": {
            "account_id",
            "serial_number",
            "license_registration_code",
            "description",
            "additional_info",
            "is_government",
        },
        "download": {"serial_number"},
    }
    supplied = {key for key in set.union(*fields.values()) if p[key] is not None}
    unexpected = supplied - fields[p["state"]]
    if unexpected:
        module.fail_json(
            msg="Parameters are not valid for state="
            + p["state"]
            + ": "
            + ", ".join(sorted(unexpected))
        )
    if p["state"] == "register" and not p["license_registration_code"]:
        module.fail_json(
            msg="license_registration_code is required when state=register"
        )
    if p["state"] == "download" and not p["serial_number"]:
        module.fail_json(msg="serial_number is required when state=download")


def execute(module, client):
    p = module.params
    if p["state"] == "download":
        return dict(changed=False, result=client.download_license(p["serial_number"]))
    if p["state"] == "lookup":
        fields = {
            "account_id": "accountId",
            "license_number": "licenseNumber",
            "license_sku": "licenseSKU",
            "registration_status": "status",
        }
        payload = {
            target: p[source]
            for source, target in fields.items()
            if p[source] is not None
        }
        return dict(changed=False, result=client.list_licenses(payload))
    fields = {
        "account_id": "accountId",
        "serial_number": "serialNumber",
        "license_registration_code": "licenseRegistrationCode",
        "description": "description",
        "additional_info": "additionalInfo",
        "is_government": "isGovernment",
    }
    payload = {
        target: p[source] for source, target in fields.items() if p[source] is not None
    }
    return dict(
        changed=True,
        result={} if module.check_mode else client.register_license(payload),
    )


def main():
    """
    Run the Ansible module and close transport after each operation.
    """
    module_args = dict(
        **common_argument_spec(),
        **{
            "state": {
                "type": "str",
                "choices": ["lookup", "register", "download"],
                "default": "lookup",
            },
            "account_id": {"type": "int"},
            "license_number": {"type": "str"},
            "license_sku": {"type": "str"},
            "registration_status": {
                "type": "str",
                "choices": ["Registered", "Pending"],
            },
            "serial_number": {"type": "str"},
            "license_registration_code": {"type": "str", "no_log": True},
            "description": {"type": "str"},
            "additional_info": {"type": "str", "no_log": True},
            "is_government": {"type": "bool"},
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
