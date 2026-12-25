"""
Shared FortiCloud Organization connection documentation.
"""


class ModuleDocFragment:
    DOCUMENTATION = r"""
options:
  forticloud_username:
    description:
    - API user ID from the downloaded credential file.
    type: str
  forticloud_password:
    description:
    - API user password. Store in Ansible Vault.
    type: str
  forticloud_access_token:
    description:
    - Existing OAuth bearer token. Mutually exclusive with username and password.
    type: str
  forticloud_client_id:
    description:
    - OAuth client ID from the credential file. Defaults to organization for OU modules and
      iam for accounts and assetmanagement for asset modules.
    type: str
  validate_certs:
    description:
    - Verify HTTPS server certificates. Enabled by default; omit unless explicitly setting false.
    type: bool
    default: true
  timeout:
    description:
    - HTTP request timeout in seconds. Must be greater than zero.
    type: int
    default: 30
"""
