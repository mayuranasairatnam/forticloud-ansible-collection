#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Manage FortiCloud organizational units.

input:
- forticloud_username (str): API user ID from the downloaded credential file.
- forticloud_password (str): API user password. Store in Ansible Vault.
- forticloud_access_token (str): Existing OAuth bearer token. Mutually exclusive with username and password.
- forticloud_client_id (str): OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules.
- validate_certs (bool): Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
- timeout (int): HTTP request timeout in seconds. Must be greater than zero.
- state (str): Use present to create or reuse a resource, absent to delete it, and lookup to read matching resources. For present, an existing OU is updated when name or description differs. OU moves are not supported by the supplied API. Choices: present, absent, lookup.
- unit_id (int): Existing OU ID. Use for renaming or deletion by ID.
- parent_id (int): Parent OU ID for creation, exact resource matching or optional lookup filtering.
- name (str): Exact OU name for writes. Optional literal name filter for lookup, interpreted by name_match.
- description (str): OU description. Omit to preserve an existing description.
- name_match (str): Literal name comparison for lookup only. All filtering happens locally.
- case_sensitive (bool): Whether lookup name matching distinguishes case. Writes always use exact case-sensitive names.

output:
- changed (bool): Whether resources changed or would change in check mode
- result (dict): Operation response. Lookup contains filtered resources; empty when a write is unnecessary or skipped in check mode.
- unit_id (int): Matching OU ID. Null for zero or multiple lookup matches and simulated creation.
"""

from ansible.module_utils.basic import AnsibleModule
from ansible_collections.netauto.forticloud.plugins.module_utils.client import (
    FortiCloudOrgClient,
    authenticate,
    common_argument_spec,
    connection_options,
    fail_request,
)
import requests

DOCUMENTATION = r"""
module: organization_unit
short_description: Manage FortiCloud organizational units
description:
- Manage FortiCloud organizational units.
- Supports check mode. Resource writes are skipped; authentication and lookup requests still
  run.
- Name-based writes identify an OU by exact name and parent_id. Deletion of nonempty units
  is rejected by the service.
- Lookup supports exact, contains, startswith and endswith name matching. Multiple matches return
  a list and unit_id=null.
version_added: 1.0.0
options:
  state:
    description:
    - Use present to create or reuse a resource, absent to delete it, and lookup to read matching
      resources.
    - For present, an existing OU is updated when name or description differs. OU moves are
      not supported by the supplied API.
    type: str
    choices:
    - present
    - absent
    - lookup
    default: present
  unit_id:
    description:
    - Existing OU ID. Use for renaming or deletion by ID.
    type: int
  parent_id:
    description:
    - Parent OU ID for creation, exact resource matching or optional lookup filtering.
    type: int
  name:
    description:
    - Exact OU name for writes. Optional literal name filter for lookup, interpreted by name_match.
    type: str
  description:
    description:
    - OU description. Omit to preserve an existing description.
    type: str
  name_match:
    type: str
    description:
    - Literal name comparison for lookup only. All filtering happens locally.
    choices:
    - exact
    - contains
    - startswith
    - endswith
    default: exact
  case_sensitive:
    type: bool
    description:
    - Whether lookup name matching distinguishes case. Writes always use exact case-sensitive
      names.
    default: true
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.forticloud.connection
notes:
- Authentication requires API credentials or an access token. The API host is fixed; TLS verification
  defaults to true.
- lookup has no required filters. parent_id, unit_id and name are optional. Name matching defaults
  to exact and case-sensitive; name_match and case_sensitive customize only lookup.
- present requires name and either unit_id or parent_id. absent requires unit_id or both parent_id
  and name. description is optional; omitted descriptions are preserved.
"""

EXAMPLES = r"""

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
"""

RETURN = r"""
result:
  description: Operation response. Lookup contains filtered resources; empty when a write is
    unnecessary or skipped in check mode.
  returned: always
  type: dict
unit_id:
  description: Matching OU ID. Null for zero or multiple lookup matches and simulated creation.
  returned: always
  type: int
"""


class FortiCloudOrg(FortiCloudOrgClient):
    """
    Organization unit lookup and mutation operations.
    """

    def list_units(self, parent_id=None, name=None):
        payload = {}
        if parent_id is not None:
            payload["parentId"] = parent_id
        if name is not None:
            payload["name"] = name
        data = self.post("units/list", payload)
        units = data["organizationUnits"]["orgUnits"]
        if not isinstance(units, list):
            raise ValueError("organizationUnits.orgUnits must be a list")
        return units

    def create_unit(self, payload):
        return self.post("units/create", payload)

    def update_unit(self, payload):
        return self.post("units/update", payload)

    def delete_unit(self, unit_id):
        # The service rejects units containing accounts or child OUs.
        return self.post("units/delete", {"id": unit_id})


def matches_name(value, name, mode="exact", case_sensitive=True):
    """
    Apply deterministic literal matching without backend wildcard semantics.
    """
    if not isinstance(value, str):
        raise ValueError("OU name must be a string")
    if not case_sensitive:
        value, name = value.casefold(), name.casefold()
    if mode == "contains":
        return name in value
    if mode == "startswith":
        return value.startswith(name)
    if mode == "endswith":
        return value.endswith(name)
    return value == name


def execute(module, client):
    p = module.params
    if p["state"] == "lookup":
        # Do not send the name to the API: its search-pattern semantics are unspecified.
        units = client.list_units(parent_id=p["parent_id"])
        if p["name"] is not None:
            units = [
                u
                for u in units
                if matches_name(
                    u.get("name", ""), p["name"], p["name_match"], p["case_sensitive"]
                )
            ]
        if p["unit_id"] is not None:
            units = [u for u in units if u["id"] == p["unit_id"]]
        return dict(
            changed=False,
            unit_id=units[0]["id"] if len(units) == 1 else None,
            result=dict(organizationUnits=dict(orgUnits=units)),
        )
    units = client.list_units()
    if not isinstance(units, list):
        raise ValueError("organizationUnits.orgUnits must be a list")
    matches = [
        u
        for u in units
        if (
            u["id"] == p["unit_id"]
            if p["unit_id"] is not None
            else u.get("parentId") == p["parent_id"] and u.get("name") == p["name"]
        )
    ]
    if len(matches) > 1:
        module.fail_json(msg="Multiple OUs match; specify unit_id")
    current = matches[0] if matches else None
    if p["state"] == "absent":
        if current is None:
            return dict(changed=False, unit_id=p["unit_id"], result={})
        result = {} if module.check_mode else client.delete_unit(current["id"])
        return dict(changed=True, unit_id=current["id"], result=result)
    if current is None:
        if p["unit_id"] is not None:
            module.fail_json(
                msg="The requested unit_id was not found; refusing to create a different OU"
            )
        if p["parent_id"] is None:
            module.fail_json(msg="parent_id is required to create an OU")
        payload = dict(parentId=p["parent_id"], name=p["name"])
        if p["description"] is not None:
            payload["desc"] = p["description"]
        result = {} if module.check_mode else client.create_unit(payload)
        created = result.get("organizationUnits", {}).get("orgUnits", [])
        return dict(
            changed=True, unit_id=created[0]["id"] if created else None, result=result
        )
    if p["parent_id"] is not None and current.get("parentId") != p["parent_id"]:
        module.fail_json(msg="Moving OUs is not supported by the supplied API")
    payload = dict(id=current["id"], name=p["name"])
    if p["description"] is not None:
        payload["desc"] = p["description"]
    changed = any(current.get(key) != value for key, value in payload.items())
    result = client.update_unit(payload) if changed and not module.check_mode else {}
    return dict(changed=changed, unit_id=current["id"], result=result)


def main():
    """
    Run the Ansible module and close transport after each operation.
    """
    module_args = dict(
        **common_argument_spec(),
        **{
            "state": {
                "type": "str",
                "choices": ["present", "absent", "lookup"],
                "default": "present",
            },
            "unit_id": {"type": "int"},
            "parent_id": {"type": "int"},
            "name": {"type": "str"},
            "name_match": {
                "type": "str",
                "choices": ["exact", "contains", "startswith", "endswith"],
                "default": "exact",
            },
            "case_sensitive": {"type": "bool", "default": True},
            "description": {"type": "str"},
        },
    )
    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
        required_if=[("state", "present", ["name"])],
    )
    if module.params["state"] == "present" and not module.params["name"]:
        module.fail_json(msg="name must not be empty when state=present")
    if (
        module.params["state"] != "lookup"
        and module.params["unit_id"] is None
        and (module.params["parent_id"] is None or not module.params["name"])
    ):
        module.fail_json(msg="Specify unit_id or both parent_id and name")
    if module.params["state"] != "lookup" and (
        module.params["name_match"] != "exact" or not module.params["case_sensitive"]
    ):
        module.fail_json(
            msg="name_match and case_sensitive only customize state=lookup; writes require exact case-sensitive names"
        )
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
