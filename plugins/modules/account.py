#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Manage FortiCloud IAM accounts.

input:
- forticloud_username (str): API user ID from the downloaded credential file.
- forticloud_password (str): API user password. Store in Ansible Vault.
- forticloud_access_token (str): Existing OAuth bearer token. Mutually exclusive with username and password.
- forticloud_client_id (str): OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules.
- validate_certs (bool): Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
- timeout (int): HTTP request timeout in seconds. Must be greater than zero.
- account_id (int): Account ID for lookup, reuse, deletion or moving one account. Required when state=absent.
- parent_id (int): ID of the parent OU.
- first_name (str): First name of the account holder.
- last_name (str): Last name of the account holder.
- company (str): Company name.
- title (str): Account title.
- address (str): Street address.
- city (str): City.
- country_id (int): Can be any countryID from response of 'getcommondata' endpoint.
- postal_code (str): Postal code.
- phone (str): Phone number.
- fax (str): Fax number.
- industry_id (int): Can be any industryID from response of 'getcommondata' endpoint.
- size_id (int): Can be any sizeID from response of 'getcommondata' endpoint.
- is_government (bool): Whether the account is a government account.
- account_state (str): Can be any state from corresponding country in response of 'getcommondata' endpoint. If no state is listed there, then any string can be used.
- state (str): Use present to create or reuse a resource, absent to delete it, and lookup to read matching resources. Use move to relocate accounts and common_data to read account reference data. Existing account fields cannot be edited by the supplied API. Choices: present, absent, lookup, move, common_data.
- account_ids (list[int]): Nonempty list of account IDs when state=move. Mutually exclusive with account_id.
- destination_parent_id (int): Destination OU ID. Required when state=move.

output:
- changed (bool): Whether resources changed or would change in check mode
- result (dict): Operation response. Lookup contains filtered resources; empty when a write is unnecessary or skipped in check mode.
- account_id (int): Matching account ID. Null for zero or multiple lookup matches and simulated creation.
- account_ids (list): Account IDs requiring a move.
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
module: account
short_description: Manage FortiCloud IAM accounts
description:
- Manage FortiCloud IAM accounts.
- Supports check mode. Resource writes are skipped; authentication and lookup requests still
  run.
- Creation uses an exact company match within parent_id. Duplicate matches require account_id.
  Existing account fields are not updated because the API has no update endpoint.
- The service creates a generated email address. Deletion removes or unlinks the account as
  defined by the service.
version_added: 1.0.0
options:
  account_id:
    description:
    - Account ID for lookup, reuse, deletion or moving one account. Required when state=absent.
    type: int
  parent_id:
    description:
    - ID of the parent OU.
    type: int
  first_name:
    description:
    - First name of the account holder.
    type: str
  last_name:
    description:
    - Last name of the account holder.
    type: str
  company:
    description:
    - Company name.
    type: str
  title:
    description:
    - Account title.
    type: str
  address:
    description:
    - Street address.
    type: str
  city:
    description:
    - City.
    type: str
  country_id:
    description:
    - Can be any countryID from response of 'getcommondata' endpoint.
    type: int
  postal_code:
    description:
    - Postal code.
    type: str
  phone:
    description:
    - Phone number.
    type: str
  fax:
    description:
    - Fax number.
    type: str
  industry_id:
    description:
    - Can be any industryID from response of 'getcommondata' endpoint.
    type: int
  size_id:
    description:
    - Can be any sizeID from response of 'getcommondata' endpoint.
    type: int
  is_government:
    description:
    - Whether the account is a government account.
    type: bool
  account_state:
    description:
    - Can be any state from corresponding country in response of 'getcommondata' endpoint. If
      no state is listed there, then any string can be used.
    type: str
  state:
    description:
    - Use present to create or reuse a resource, absent to delete it, and lookup to read matching
      resources.
    - Use move to relocate accounts and common_data to read account reference data. Existing
      account fields cannot be edited by the supplied API.
    type: str
    choices:
    - present
    - absent
    - lookup
    - move
    - common_data
    default: present
  account_ids:
    description:
    - Nonempty list of account IDs when state=move. Mutually exclusive with account_id.
    type: list
    elements: int
  destination_parent_id:
    description:
    - Destination OU ID. Required when state=move.
    type: int
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.forticloud.connection
notes:
- Authentication requires API credentials or an access token. The API host is fixed; omit validate_certs
  unless disabling verification.
- lookup requires parent_id or account_id; company is an optional exact-name filter. Both IDs
  intersect when supplied together.
- present requires account_id or both parent_id and company. New creation additionally requires
  first_name, last_name, address, city, account_state, country_id, postal_code and phone.
- absent requires account_id. move requires destination_parent_id and either account_id or a
  nonempty account_ids list. common_data requires no resource IDs.
"""

EXAMPLES = r"""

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
"""

RETURN = r"""
result:
  description: Operation response. Lookup contains filtered resources; empty when a write is
    unnecessary or skipped in check mode.
  returned: always
  type: dict
account_id:
  description: Matching account ID. Null for zero or multiple lookup matches and simulated creation.
  returned: when state is present, absent or lookup
  type: int
account_ids:
  description: Account IDs requiring a move.
  returned: when state=move
  type: list
  elements: int
"""


CREATE_FIELDS = {
    "parent_id": "parentId",
    "first_name": "firstName",
    "last_name": "lastName",
    "company": "company",
    "title": "title",
    "address": "address",
    "city": "city",
    "account_state": "state",
    "country_id": "countryId",
    "postal_code": "postalCode",
    "phone": "phone",
    "fax": "fax",
    "industry_id": "industryId",
    "size_id": "sizeId",
    "is_government": "isGovernment",
}


class FortiCloudOrg(FortiCloudOrgClient):
    """
    IAM account lookup, creation and deletion operations.
    """

    service = "iam"

    def list_accounts(self, payload):
        accounts = self.post("accounts/list", payload)["accounts"]
        if not isinstance(accounts, list):
            raise ValueError("accounts must be a list")
        return accounts

    def get_common_data(self):
        return self.post("accounts/getcommondata")

    def get_account(self, account_id):
        accounts = self.list_accounts({"accountId": account_id})
        return next((a for a in accounts if a["id"] == account_id), None)

    def move_accounts(self, destination_parent_id, account_ids):
        return self.post(
            "accounts/move",
            dict(destinationParentId=destination_parent_id, accountIds=account_ids),
        )

    def create_account(self, payload):
        return self.post("accounts/create", payload)

    def delete_account(self, account_id):
        return self.post("accounts/delete", {"accountId": account_id})


def execute_move(module, client):
    p = module.params
    account_ids = p["account_ids"] or (
        [p["account_id"]] if p["account_id"] is not None else []
    )
    if not account_ids:
        module.fail_json(msg="account_ids must not be empty")
    pending = []
    for account_id in dict.fromkeys(account_ids):
        current = client.get_account(account_id)
        if current is None:
            module.fail_json(msg="An account_id was not found; no accounts were moved")
        if current["parentId"] != p["destination_parent_id"]:
            pending.append(account_id)
    result = {}
    if pending and not module.check_mode:
        result = client.move_accounts(p["destination_parent_id"], pending)
    return dict(changed=bool(pending), account_ids=pending, result=result)


def execute(module, client):
    p = module.params
    if p["state"] == "common_data":
        return dict(changed=False, result=client.get_common_data())
    if p["state"] == "move":
        return execute_move(module, client)
    if p["state"] == "lookup":
        filters = {}
        if p["parent_id"] is not None:
            filters["parentId"] = p["parent_id"]
        if p["account_id"] is not None:
            filters["accountId"] = p["account_id"]
        accounts = client.list_accounts(filters)
        if p["company"] is not None:
            accounts = [a for a in accounts if a.get("company") == p["company"]]
        return dict(
            changed=False,
            account_id=accounts[0]["id"] if len(accounts) == 1 else None,
            result=dict(accounts=accounts),
        )
    filters = (
        {"accountId": p["account_id"]}
        if p["account_id"] is not None
        else {"parentId": p["parent_id"]}
    )
    accounts = client.list_accounts(filters)
    if not isinstance(accounts, list):
        raise ValueError("accounts must be a list")
    matches = [
        a
        for a in accounts
        if (
            a["id"] == p["account_id"]
            if p["account_id"] is not None
            else a.get("company") == p["company"]
            and a.get("parentId") == p["parent_id"]
        )
    ]
    if len(matches) > 1:
        module.fail_json(msg="Multiple accounts match; specify account_id")
    current = matches[0] if matches else None
    if p["state"] == "absent":
        result = (
            client.delete_account(current["id"])
            if current and not module.check_mode
            else {}
        )
        return dict(
            changed=current is not None, account_id=p["account_id"], result=result
        )
    if current:
        return dict(changed=False, account_id=current["id"], result={})
    if p["account_id"] is not None:
        module.fail_json(
            msg="The requested account_id was not found; refusing to create a different account"
        )
    required = [
        "parent_id",
        "first_name",
        "last_name",
        "company",
        "address",
        "city",
        "account_state",
        "country_id",
        "postal_code",
        "phone",
    ]
    missing = [field for field in required if p[field] is None or p[field] == ""]
    if missing:
        module.fail_json(msg="Account creation requires: " + ", ".join(missing))
    payload = {
        target: p[source]
        for source, target in CREATE_FIELDS.items()
        if p[source] is not None
    }
    result = {} if module.check_mode else client.create_account(payload)
    created = result.get("organizationUnits", {}).get("accounts", {})
    return dict(changed=True, account_id=created.get("id"), result=result)


def validate_parameters(module):
    """
    Validate each action before authenticating or writing resources.
    """
    p = module.params
    if p["state"] == "move":
        if p["destination_parent_id"] is None:
            module.fail_json(msg="destination_parent_id is required when state=move")
        if p["account_id"] is not None and p["account_ids"] is not None:
            module.fail_json(msg="Specify account_id or account_ids, not both")
        if not p["account_ids"] and p["account_id"] is None:
            module.fail_json(
                msg="Specify account_id or a nonempty account_ids list when state=move"
            )
        if p["account_ids"] == []:
            module.fail_json(msg="account_ids must not be empty")
        return
    if p["account_ids"] is not None or p["destination_parent_id"] is not None:
        module.fail_json(
            msg="account_ids and destination_parent_id are only valid when state=move"
        )
    if p["state"] == "lookup":
        if p["account_id"] is None and p["parent_id"] is None:
            module.fail_json(msg="Specify account_id or parent_id when state=lookup")
    elif (
        p["state"] == "present"
        and p["account_id"] is None
        and (p["parent_id"] is None or not p["company"])
    ):
        module.fail_json(msg="Specify account_id or both parent_id and company")


def main():
    """
    Run the Ansible module and close transport after each operation.
    """
    module_args = dict(
        **common_argument_spec(),
        **{
            "account_id": {"type": "int"},
            "account_ids": {"type": "list", "elements": "int"},
            "destination_parent_id": {"type": "int"},
            "parent_id": {"type": "int"},
            "first_name": {"type": "str"},
            "last_name": {"type": "str"},
            "company": {"type": "str"},
            "title": {"type": "str"},
            "address": {"type": "str"},
            "city": {"type": "str"},
            "country_id": {"type": "int"},
            "postal_code": {"type": "str"},
            "phone": {"type": "str"},
            "fax": {"type": "str"},
            "industry_id": {"type": "int"},
            "size_id": {"type": "int"},
            "is_government": {"type": "bool"},
            "account_state": {"type": "str"},
            "state": {
                "type": "str",
                "choices": ["present", "absent", "lookup", "move", "common_data"],
                "default": "present",
            },
        },
    )
    module = AnsibleModule(
        argument_spec=module_args,
        supports_check_mode=True,
        required_if=[("state", "absent", ["account_id"])],
    )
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
