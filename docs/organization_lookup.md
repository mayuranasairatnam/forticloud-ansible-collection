# Organization unit lookup

[Back to README](../README.md)

## Lookup example

Use `netauto.forticloud.organization_unit` with `state: lookup` or the
[organization lookup playbook](../playbooks/organization_lookup.yml).

```yaml
- name: Find customer OUs by a name fragment
  netauto.forticloud.organization_unit:
    forticloud_username: "{{ forticloud_username }}"
    forticloud_password: "{{ forticloud_password }}"
    state: lookup
    parent_id: 123
    name: customer
    name_match: contains
    case_sensitive: false
  register: matching_units
```

## Matching options

| Option | Meaning |
| --- | --- |
| `name_match: exact` | Full literal name equality; default |
| `name_match: contains` | Name contains the literal text |
| `name_match: startswith` | Name begins with the literal text |
| `name_match: endswith` | Name ends with the literal text |
| `case_sensitive: true` | Distinguish letter case; default |
| `case_sensitive: false` | Compare Unicode case-folded names |

The API receives only the optional parent filter. Name matching is local and
does not rely on undocumented wildcard behavior. Text such as `.*` or `*` is
literal. Omit `name` to return all accessible units under the optional parent.
An empty name matches only empty names in exact mode, and all names in the
other modes. An optional `unit_id` intersects with the name and parent filters.

## Results and check mode

Read matches from `matching_units.result.organizationUnits.orgUnits`.
`matching_units.unit_id` is set only for exactly one match; zero or multiple
matches return null. Lookup never modifies resources, including in check mode.
Before passing a lookup ID to another task, assert that it is not null.

## Run the playbook

```sh
ansible-playbook playbooks/organization_lookup.yml \
  --ask-vault-pass \
  -e forticloud_name_match=contains -e forticloud_case_sensitive=false
```

Broad matching and case-insensitive matching are restricted to lookup. Creating,
editing or deleting OUs still uses exact case-sensitive names or explicit IDs.
See [module reference](modules.md) and [API quotas](authentication.md#limits-and-quotas).
