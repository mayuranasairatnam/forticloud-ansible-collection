#!/usr/bin/python
# -*- coding: utf-8 -*-
"""
Look up, register and maintain FortiCloud asset products.

input:
- forticloud_username (str): API user ID from the downloaded credential file.
- forticloud_password (str): API user password. Store in Ansible Vault.
- forticloud_access_token (str): Existing OAuth bearer token. Mutually exclusive with username and password.
- forticloud_client_id (str): OAuth client ID from the credential file. Defaults to organization for OU modules and iam for accounts and assetmanagement for asset modules.
- validate_certs (bool): Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
- timeout (int): HTTP request timeout in seconds. Must be greater than zero.
- serial_number (str): Exact product serial number for lookup or modify.
- serial_numbers (list[str]): Nonempty serial number list for decommission.
- expire_before (str): ISO 8601 cutoff for entitlement expiry. Required for inventory when serial_pattern is omitted. Returns only products with matching entitlements; not an unfiltered asset list.
- product_model (str): Optional product model lookup filter.
- registration_status (str): Registration status filter for lookup.
- account_id (int): Target FortiCloud account ID, not an Organization or OU ID. Required by the API for Organization-scoped inventory and registration. Optional with Local scope; exact lookup uses it as an optional ownership check.
- registration_units (list[dict]): Product registration batch containing between 1 and 10 units.
- locations (list[dict]): Locations referenced by registration units.
- description (str): Desired description for modify. Omit to preserve it; empty string clears it.
- location (dict): Desired physical location for modify. Omit to preserve it; use clear_location to remove it.
- clear_location (bool): Explicitly remove the current product location when action=modify.
- action (str): lookup reads one exact serial_number in full, or searches entitled products using serial_pattern or expire_before. register registers a batch. modify changes description and/or physical location. decommission marks products out of service.
- serial_pattern (str): Product inventory search filter. At least one of serial_pattern or expire_before is required when serial_number is omitted. Optional with expire_before.

output:
- changed (bool): Whether resources changed or would change in check mode
- result (dict): API response with echoed secret fields removed. Lookup returns assetDetails or assets; modify returns responses keyed by changed field. Empty for skipped or unnecessary writes.
- serial_numbers (list): Serials requiring the selected batch mutation.
- modified_fields (list): Fields changed or planned for modification.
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
module: product
short_description: Look up, register and maintain FortiCloud asset products
description:
- Lookup by exact serial_number returns full product details. Lookup by serial_pattern or expire_before
  lists entitled products.
- Modify reconciles only the supplied description and/or location.
- Registration always submits a batch of 1 to 10 units and is not guaranteed idempotent.
  Decommissioning is explicit; the API has no product deletion endpoint.
- Supports check mode. Reads still run; writes are skipped. Multi-field modifications use separate
  API calls and have no rollback.
version_added: 1.0.0
options:
  serial_number:
    type: str
    description:
    - Exact product serial number for lookup or modify.
  serial_numbers:
    type: list
    description:
    - Nonempty serial number list for decommission.
    elements: str
  expire_before:
    type: str
    description:
    - ISO 8601 cutoff for entitlement expiry. Required for inventory when serial_pattern is
      omitted. Returns only products with matching entitlements; not an unfiltered asset list.
  product_model:
    type: str
    description:
    - Optional product model lookup filter.
  registration_status:
    type: str
    description:
    - Registration status filter for lookup.
    choices:
    - Registered
    - Pending
  account_id:
    type: int
    description:
    - Target FortiCloud account ID, not an Organization or OU ID. Required by the API for Organization-scoped
      inventory and registration. Optional with Local scope; exact lookup uses it as an optional
      ownership check.
  registration_units:
    type: list
    description:
    - Product registration batch containing between 1 and 10 units.
    elements: dict
    options:
      serial_number:
        type: str
        description:
        - Product serial number.
        required: true
      folder_id:
        type: int
        description:
        - Optional asset folder ID.
      contract_number:
        type: str
        description:
        - Optional contract to register with the product.
      description:
        type: str
        description:
        - Description assigned during registration.
      asset_group_ids:
        type: str
        description:
        - Asset group IDs encoded as a JSON array string, as required by the API.
      replaced_serial_number:
        type: str
        description:
        - Replaced product serial number for RMA.
      additional_info:
        type: str
        description:
        - Extra product registration information.
      cloud_key:
        type: str
        description:
        - Product cloud registration key.
      is_government:
        type: bool
        description:
        - Whether the product is for government use.
      location:
        type: dict
        description:
        - Location reference into the locations array.
        options:
          ref:
            type: str
            description:
            - 'Reference such as #/locations/0.'
            required: true
  locations:
    type: list
    description:
    - Locations referenced by registration units.
    elements: dict
    options:
      company:
        type: str
        description:
        - Location company.
      address:
        type: str
        description:
        - Street address.
      city:
        type: str
        description:
        - City.
      state_or_province:
        type: str
        description:
        - State or province; some countries require a standard two-letter abbreviation.
      country_code:
        type: str
        description:
        - ISO 3166-1 alpha-2 country code.
      postal_code:
        type: str
        description:
        - Postal code.
      email:
        type: str
        description:
        - Location email.
      phone:
        type: str
        description:
        - Phone in +<country code> <number> format.
      fax:
        type: str
        description:
        - Fax in +<country code> <number> format.
  description:
    type: str
    description:
    - Desired description for modify. Omit to preserve it; empty string clears it.
  location:
    type: dict
    description:
    - Desired physical location for modify. Omit to preserve it; use clear_location to remove
      it.
    options:
      company:
        type: str
        description:
        - Location company.
      address:
        type: str
        description:
        - Street address.
      city:
        type: str
        description:
        - City.
      state_or_province:
        type: str
        description:
        - State or province; some countries require a standard two-letter abbreviation.
      country_code:
        type: str
        description:
        - ISO 3166-1 alpha-2 country code.
      postal_code:
        type: str
        description:
        - Postal code.
      email:
        type: str
        description:
        - Location email.
      phone:
        type: str
        description:
        - Phone in +<country code> <number> format.
      fax:
        type: str
        description:
        - Fax in +<country code> <number> format.
  clear_location:
    type: bool
    description:
    - Explicitly remove the current product location when action=modify.
    default: false
  action:
    type: str
    description:
    - lookup reads one exact serial_number in full, or searches entitled products using serial_pattern
      or expire_before.
    - register registers a batch. modify changes description and/or physical location. decommission
      marks products out of service.
    choices:
    - lookup
    - register
    - modify
    - decommission
    default: lookup
  serial_pattern:
    type: str
    description:
    - Product inventory search filter. At least one of serial_pattern or expire_before is required
      when serial_number is omitted. Optional with expire_before.
author:
- Mayuran Asairatnam
extends_documentation_fragment:
- netauto.forticloud.connection
notes:
- Exact lookup requires serial_number and returns result.assetDetails. account_id is an optional
  ownership check. Do not combine exact serial lookup with list-search filters.
- Inventory lookup requires serial_pattern or expire_before. Organization scope additionally
  requires account_id; Local scope does not. Results are in result.assets. Only products with
  matching entitlements are listed.
- product_model and registration_status are optional inventory filters and cannot replace serial_pattern
  or expire_before. Combined filters narrow the search.
- register requires 1 to 10 registration_units and account_id for Organization scope. modify
  requires serial_number and description, location or clear_location. decommission requires
  nonempty serial_numbers.
- The API host is fixed and TLS verification defaults to true. Omit validate_certs unless explicitly
  disabling it.
"""


EXAMPLES = r"""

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
"""


RETURN = r"""
result:
  description: >-
    API response with echoed secret fields removed. Lookup returns assetDetails or assets; modify returns responses keyed by changed field. Empty for skipped or unnecessary writes.
  returned: always
  type: dict
serial_numbers:
  description: Serials requiring the selected batch mutation.
  returned: for decommission
  type: list
  elements: str
modified_fields:
  type: list
  elements: str
  description: Fields changed or planned for modification.
  returned: for modify
"""


LOCATION_FIELDS = {
    "company": "company",
    "address": "address",
    "city": "city",
    "state_or_province": "stateOrProvince",
    "country_code": "countryCode",
    "postal_code": "postalCode",
    "email": "email",
    "phone": "phone",
    "fax": "fax",
}
REGISTRATION_FIELDS = {
    "serial_number": "serialNumber",
    "folder_id": "folderId",
    "contract_number": "contractNumber",
    "description": "description",
    "asset_group_ids": "assetGroupIds",
    "replaced_serial_number": "replacedSerialNumber",
    "additional_info": "additionalInfo",
    "cloud_key": "cloudKey",
    "is_government": "isGovernment",
    "location": "location",
}


def mapped(values, fields):
    """
    Translate public snake_case names and preserve false, zero and empty strings.
    """
    return {
        target: values[source]
        for source, target in fields.items()
        if values.get(source) is not None
    }


class FortiCloudOrg(AssetManagementClient):
    """
    Product operations through Asset Management V3.
    """

    def list_products(self, payload):
        data = self.post("products/list", payload)
        if not isinstance(data.get("assets"), list):
            raise ValueError("assets must be a list")
        return data

    def get_details(self, serial_number):
        data = self.post("products/details", {"serialNumber": serial_number})
        details = data.get("assetDetails")
        if (
            not isinstance(details, dict)
            or details.get("serialNumber") != serial_number
        ):
            raise ValueError("assetDetails must describe the requested serial number")
        return data

    def register_products(self, payload):
        return self.post("products/register", payload)

    def update_description(self, serial_number, description):
        return self.post(
            "products/description",
            dict(serialNumber=serial_number, description=description),
        )

    def update_location(self, serial_number, location):
        return self.post(
            "products/location", dict(serialNumber=serial_number, location=location)
        )

    def decommission_products(self, serial_numbers):
        return self.post("products/decommission", dict(serialNumbers=serial_numbers))


def validate_parameters(module):
    p = module.params
    action = p["action"]
    fields = {
        "lookup": {
            "serial_number",
            "serial_pattern",
            "expire_before",
            "product_model",
            "registration_status",
            "account_id",
        },
        "register": {"account_id", "registration_units", "locations"},
        "modify": {"serial_number", "description", "location", "clear_location"},
        "decommission": {"serial_numbers"},
    }
    supplied = {
        key
        for key in set.union(*fields.values())
        if p[key] is not None and p[key] is not False
    }
    unexpected = supplied - fields[action]
    if unexpected:
        module.fail_json(
            msg="Parameters are not valid for action="
            + action
            + ": "
            + ", ".join(sorted(unexpected))
        )
    if action == "lookup":
        if not (p["serial_number"] or p["serial_pattern"] or p["expire_before"]):
            module.fail_json(
                msg="serial_number, serial_pattern or expire_before is required for lookup"
            )
        if p["serial_number"] and (
            p["serial_pattern"] is not None
            or p["expire_before"] is not None
            or p["product_model"] is not None
            or p["registration_status"] is not None
        ):
            module.fail_json(
                msg="Use serial_number for one exact product, or serial_pattern/expire_before with search filters"
            )
        if p["expire_before"]:
            from datetime import datetime

            try:
                datetime.fromisoformat(p["expire_before"].replace("Z", "+00:00"))
            except ValueError:
                module.fail_json(msg="expire_before must be an ISO 8601 date/time")
    if action == "modify":
        if not p["serial_number"]:
            module.fail_json(msg="serial_number is required for modify")
        if p["clear_location"] and p["location"] is not None:
            module.fail_json(msg="location and clear_location are mutually exclusive")
        if p["location"] is not None and not mapped(p["location"], LOCATION_FIELDS):
            module.fail_json(msg="Supply a nonempty location or clear_location=true")
        if (
            p["description"] is None
            and p["location"] is None
            and not p["clear_location"]
        ):
            module.fail_json(
                msg="modify requires description, location or clear_location=true"
            )
    if action == "decommission":
        if not p["serial_numbers"] or any(not s for s in p["serial_numbers"]):
            module.fail_json(
                msg="serial_numbers must be a nonempty list of nonempty serial numbers"
            )
    if action == "register":
        if not p["registration_units"]:
            module.fail_json(msg="registration_units must not be empty")
        if len(p["registration_units"]) > 10:
            module.fail_json(
                msg="Product registration supports at most 10 units per batch"
            )
        serials = [u.get("serial_number") for u in p["registration_units"]]
        if any(not s for s in serials) or len(set(serials)) != len(serials):
            module.fail_json(
                msg="Registration units require unique nonempty serial_number values"
            )
        locations = p["locations"] or []
        for unit in p["registration_units"]:
            if unit.get("asset_group_ids") is not None:
                import json

                try:
                    groups = json.loads(unit["asset_group_ids"])
                except ValueError:
                    module.fail_json(
                        msg="asset_group_ids must encode a JSON array of integers"
                    )
                if not isinstance(groups, list) or any(
                    type(g) is not int for g in groups
                ):
                    module.fail_json(
                        msg="asset_group_ids must encode a JSON array of integers"
                    )
            if unit.get("location") is not None:
                ref = unit["location"].get("ref", "")
                import re

                if not re.fullmatch(r"#/locations/[0-9]+", ref) or int(
                    ref.rsplit("/", 1)[1]
                ) >= len(locations):
                    module.fail_json(
                        msg="Each location ref must select an existing locations entry"
                    )


def execute(module, client):
    p = module.params
    action = p["action"]
    if action == "lookup":
        if p["serial_number"]:
            result = client.get_details(p["serial_number"])
            if (
                p["account_id"] is not None
                and result["assetDetails"].get("accountId") != p["account_id"]
            ):
                module.fail_json(msg="The product does not belong to account_id")
            return dict(changed=False, result=result)
        payload = mapped(
            p,
            {
                "serial_pattern": "serialNumber",
                "expire_before": "expireBefore",
                "product_model": "productModel",
                "registration_status": "status",
                "account_id": "accountId",
            },
        )
        return dict(changed=False, result=client.list_products(payload))
    if action == "register":
        payload = {
            "registrationUnits": [
                mapped(u, REGISTRATION_FIELDS) for u in p["registration_units"]
            ]
        }
        if p["account_id"] is not None:
            payload["accountId"] = p["account_id"]
        if p["locations"] is not None:
            payload["locations"] = [
                mapped(location, LOCATION_FIELDS) for location in p["locations"]
            ]
        if module.check_mode:
            return dict(changed=True, result={})
        result = client.register_products(payload)
        if result.get("status") == 1:
            module.fail_json(
                msg="Product registration partially fulfilled; inspect result before retrying unsuccessful units",
                changed=True,
                result=result,
            )
        if result.get("status") == 2:
            module.fail_json(
                msg="Product registration was not fulfilled; no products were registered",
                changed=False,
                result=result,
            )
        return dict(changed=True, result=result)
    if action == "modify":
        current = client.get_details(p["serial_number"])["assetDetails"]
        changes = {}
        if (
            p["description"] is not None
            and current.get("description") != p["description"]
        ):
            changes["description"] = p["description"]
        if p["location"] is not None or p["clear_location"]:
            desired = (
                None if p["clear_location"] else mapped(p["location"], LOCATION_FIELDS)
            )
            location = current.get("location")
            differs = (
                location is not None
                if desired is None
                else (
                    not isinstance(location, dict)
                    or any(location.get(k) != v for k, v in desired.items())
                )
            )
            if differs:
                changes["location"] = desired
        results = {}
        if not module.check_mode:
            for field, desired in changes.items():
                try:
                    if field == "description":
                        results[field] = client.update_description(
                            p["serial_number"], desired
                        )
                    else:
                        results[field] = client.update_location(
                            p["serial_number"], desired
                        )
                except (
                    requests.exceptions.RequestException,
                    ValueError,
                    KeyError,
                    TypeError,
                ):
                    module.fail_json(
                        msg="Product modification failed; earlier changes are not rolled back",
                        changed=bool(results),
                        result=results,
                        failed_field=field,
                    )
        return dict(
            changed=bool(changes), modified_fields=list(changes), result=results
        )
    # Read all requested serials before decommissioning any product.
    pending = []
    for serial in dict.fromkeys(p["serial_numbers"]):
        current = client.get_details(serial)["assetDetails"]
        if type(current.get("isDecommissioned")) is not bool:
            raise ValueError("assetDetails.isDecommissioned must be a boolean")
        if not current["isDecommissioned"]:
            pending.append(serial)
    result = {}
    if pending and not module.check_mode:
        result = client.decommission_products(pending)
    return dict(changed=bool(pending), serial_numbers=pending, result=result)


def main():
    """
    Run the Ansible module and close transport after each operation.
    """
    module_args = dict(
        **common_argument_spec(),
        **{
            "action": {
                "type": "str",
                "choices": [
                    "lookup",
                    "register",
                    "modify",
                    "decommission",
                ],
                "default": "lookup",
            },
            "serial_number": {"type": "str"},
            "serial_pattern": {"type": "str"},
            "serial_numbers": {"type": "list", "elements": "str"},
            "expire_before": {"type": "str"},
            "product_model": {"type": "str"},
            "registration_status": {
                "type": "str",
                "choices": ["Registered", "Pending"],
            },
            "account_id": {"type": "int"},
            "registration_units": {
                "type": "list",
                "elements": "dict",
                "options": {
                    "serial_number": {"type": "str", "required": True},
                    "folder_id": {"type": "int"},
                    "contract_number": {"type": "str"},
                    "description": {"type": "str"},
                    "asset_group_ids": {"type": "str"},
                    "replaced_serial_number": {"type": "str"},
                    "additional_info": {"type": "str", "no_log": True},
                    "cloud_key": {"type": "str", "no_log": True},
                    "is_government": {"type": "bool"},
                    "location": {
                        "type": "dict",
                        "options": {"ref": {"type": "str", "required": True}},
                    },
                },
            },
            "locations": {
                "type": "list",
                "elements": "dict",
                "options": {
                    "company": {"type": "str"},
                    "address": {"type": "str"},
                    "city": {"type": "str"},
                    "state_or_province": {"type": "str"},
                    "country_code": {"type": "str"},
                    "postal_code": {"type": "str"},
                    "email": {"type": "str"},
                    "phone": {"type": "str"},
                    "fax": {"type": "str"},
                },
            },
            "description": {"type": "str"},
            "location": {
                "type": "dict",
                "options": {
                    "company": {"type": "str"},
                    "address": {"type": "str"},
                    "city": {"type": "str"},
                    "state_or_province": {"type": "str"},
                    "country_code": {"type": "str"},
                    "postal_code": {"type": "str"},
                    "email": {"type": "str"},
                    "phone": {"type": "str"},
                    "fax": {"type": "str"},
                },
            },
            "clear_location": {"type": "bool", "default": False},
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
