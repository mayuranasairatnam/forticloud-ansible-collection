# Customer offboarding

[Back to README](../README.md)

## Workflow

The [offboarding playbook](../playbooks/organization_offboarding.yml) removes or unlinks one
explicit account ID and then removes the explicit OU ID. Both variables are
mandatory. The playbook never enumerates and deletes all customer accounts.

## Prerequisites and inputs

Confirm the account and OU IDs and check for remaining child resources before removing the account.

## Run the playbook

```sh
ansible-playbook playbooks/organization_offboarding.yml --ask-vault-pass
```

## Execution and retries

Use the `account_id` and `unit_id` returned by onboarding as
`forticloud_account_id` and `forticloud_unit_id` in the private variables.
The API defines account deletion as deletion/unlinking from the organization.
It does not establish deletion of the underlying FortiCloud identity.

OU deletion is rejected by the service while child OUs or accounts remain.
The collection does not recursively delete children, detach devices or manage
IAM users, profiles and roles; those endpoints are absent from the supplied JSON.
If deleting an account succeeds but deleting its OU fails, the account operation
is not rolled back. Repeated removals of already absent visible resources are
unchanged. Lookup visibility is limited to the API user's permissions.

## Check mode and limitations

Check mode reads current state and reports planned changes without deletion.
Because the account remains in the OU during a dry run, a planned OU removal
does not establish that the live service will accept it. The service enforces
its nonempty-OU restriction on the actual delete request.

Review [authentication and quotas](authentication.md) before live execution.

## Related guides

See [installation](installation.md) and [authentication](authentication.md) for setup and API permissions.
