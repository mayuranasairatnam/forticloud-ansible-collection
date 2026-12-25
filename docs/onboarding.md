# Customer onboarding

[Back to README](../README.md)

## Workflow

The [onboarding playbook](../playbooks/organization_onboarding.yml) creates or reuses an OU
under an explicit parent ID, then creates or reuses a customer account within it.
The resulting OU and account IDs are printed for later offboarding.
Configure the inline `vars:` block in the
[onboarding playbook](../playbooks/organization_onboarding.yml).

## Prerequisites and inputs

Set the parent OU ID and customer details in the private playbook variables.

## Run the playbook

```sh
ansible-playbook playbooks/organization_onboarding.yml --ask-vault-pass
```

## Execution and retries

OU lookup uses an exact name and parent match. Account lookup uses an exact
company and parent match. Multiple matches fail; resolve duplicates with explicit
IDs using the individual modules. OU descriptions are reconciled. Existing account
fields are not updated because the API has no update endpoint. New accounts get
a service-generated email address; there is no email input.

## Check mode and limitations

Each module supports check mode, but a full dry run cannot obtain IDs for new
resources. The playbook stops after the OU task in check mode so it will not
pass a nonexistent OU ID to the account task. Check the account module separately
with an existing parent ID when required. There is no rollback across tasks;
an account failure may leave the OU created by the previous task.

## Related guides

The workflow performs OAuth authentication, resource lookups and writes as needed.
Respect the maximum 100 calls per minute and 3000 calls per hour across all API
consumers. See [authentication](authentication.md) for credentials and scheduling.
