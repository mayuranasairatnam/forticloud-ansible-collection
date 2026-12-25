# Installation and configuration

[Back to README](../README.md)

## Requirements

Use Python 3.12–3.14, Ansible Core and Requests 2.31 or later (below 3.0)
on the host executing the modules. The example playbooks execute on localhost.
Create a FortiCloud IAM API user and grant the required portal permissions and
Organization scope; see [authentication](authentication.md).

## Install the collection

Download the collection archive from
[Latest release](https://github.com/mayuranasairatnam/forticloud-ansible-collection/releases/latest)
when published, or build it from source:

```sh
core_spec=$(awk -F"'" '/^requires_ansible:/ {print $2}' meta/runtime.yml)
python3 -m pip install "ansible-core${core_spec}" 'requests>=2.31.0,<3.0.0' \
  'pytest>=7.4' 'PyYAML>=6.0'
ansible-galaxy collection build --output-path dist
ansible-galaxy collection install dist/netauto-forticloud-1.0.0.tar.gz --force
```

For a downloaded archive, replace the filename with its actual version.
Install `requests` in the Python environment executing modules.

## Configure the playbook

Each example playbook contains its own `vars:` block with the required values
and commented optional settings. There is no separate variables directory.
Copy the chosen playbook to a private location and replace the placeholders.
Generate an encrypted password value with:

```sh
ansible-vault encrypt_string --name forticloud_password
```

Paste that encrypted value into the playbook's `vars:` block.

Edit the inline variables with the API user ID, Vault-encrypted password,
existing parent OU ID, customer OU name and account details. Obtain valid country,
state, industry and size values using `netauto.forticloud.account` with `state: common_data`.
Backend IDs are deployment-specific and must be supplied explicitly.

```sh
ansible-playbook playbooks/organization_onboarding.yml --ask-vault-pass
ansible-playbook playbooks/organization_offboarding.yml --ask-vault-pass
ansible-doc netauto.forticloud.organization_unit
```

Use `ansible_python_interpreter` if localhost must use a specific Python
with Requests installed. Keep private files out of version control.
Review [onboarding](onboarding.md), [offboarding](offboarding.md) and the
[API quotas](authentication.md#limits-and-quotas) before live execution.

## Connection settings

Use FortiCloud API credentials or a bearer token for the target service. Organization, IAM and Asset Management use different client IDs. See [connection settings](authentication.md#connection-settings).

## First run

For product/contract/license inventory, edit the `vars:` block in
[asset_inventory.yml](../playbooks/asset_inventory.yml).

Replace the API user and password placeholders. For Organization scope, set
`forticloud_asset_account_id` to the target account ID. Product inventory requires
`forticloud_serial_pattern` or `forticloud_expire_before`; neither a username nor
an account ID supplies this filter automatically. Set the cutoff or pattern to
match the intended query. Set `forticloud_show_products: true` to display records.

```sh
ansible-playbook playbooks/asset_inventory.yml \
  --ask-vault-pass
```

For Local scope, set the playbook variable `forticloud_scope: local`; account ID
is optional. `forticloud_scope` is a playbook validation setting, not a module
argument. See [Filters and examples](filters.md) for required fields, optional
filters, exact serial lookups and organization-unit name searches.

No API hostname is configured. TLS verification is already enabled; leave
`validate_certs` out unless you explicitly need to set it to false.

When reinstalling a locally rebuilt 1.0.0 archive, use `--force` so Ansible
replaces the previous copy rather than retaining the same installed version.

## Updates and migration

After an update, run `ansible-galaxy collection list netauto.forticloud` and check which installation your playbook uses. Keep private variables outside the collection.

## TLS certificate verification

Keep certificate verification enabled. Check the hostname and trust chain on the execution host if a connection fails.
