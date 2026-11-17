"""Offline FortiCloud authentication, API and workflow regression tests."""

import importlib
from unittest.mock import Mock

import pytest
import requests
from ansible_collections.netauto.forticloud.plugins.module_utils.client import (
    AssetManagementClient,
    FortiCloudOrgClient,
    FortiCloudOrgSession,
    common_argument_spec,
    connection_options,
    fail_request,
)


class ClientModuleFailure(Exception):
    pass


class ClientModule:
    def __init__(self, **params):
        self.params = {k: v.get("default") for k, v in common_argument_spec().items()}
        self.params.update(forticloud_username="api-user", forticloud_password="secret")
        self.params.update(params)

    def fail_json(self, **result):
        raise ClientModuleFailure(result["msg"])


def response(payload, code=200):
    result = Mock()
    result.json.return_value = payload
    result.status_code = code
    return result


@pytest.mark.parametrize("service", ["organization", "iam"])
def test_oauth_client_id_and_bearer_header(service):
    client = FortiCloudOrgClient()
    client.service = service
    client.session = Mock()
    client.session.post.side_effect = [
        response({"access_token": "oauth-secret"}),
        response({"status": 0}),
    ]
    client.login("api-user", "password")
    auth = client.session.post.call_args_list[0]
    assert auth.args == ("https://customerapiauth.fortinet.com/api/v1/oauth/token",)
    assert auth.kwargs["json"] == dict(
        username="api-user",
        password="password",
        client_id=service,
        grant_type="password",
    )
    client.post("units/list")
    call = client.session.post.call_args_list[1]
    assert (
        call.args[0] == f"https://support.fortinet.com/ES/api/{service}/v1/units/list"
    )
    assert call.kwargs["headers"]["Authorization"] == "Bearer oauth-secret"
    assert call.kwargs["json"] == {}
    client.logout()
    assert client.api_token is None
    client.session.close.assert_called_once()


def test_credential_file_client_id_override():
    client = FortiCloudOrgClient()
    client.session = Mock()
    client.session.post.return_value = response({"access_token": "token"})
    client.login("api-user", "password", client_id="credential-file-value")
    assert (
        client.session.post.call_args.kwargs["json"]["client_id"]
        == "credential-file-value"
    )


def test_supplied_token_skips_oauth_and_needs_no_revoke():
    client = FortiCloudOrgClient()
    client.session = Mock()
    client.login(access_token="existing-token")
    assert client.api_token == "existing-token"
    client.session.post.assert_not_called()
    client.logout()
    client.session.post.assert_not_called()


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        "unexpected",
        {},
        {"access_token": None},
        {"access_token": 1},
        {"access_token": ""},
    ],
)
def test_missing_oauth_token_is_rejected(payload):
    client = FortiCloudOrgClient()
    client.session = Mock()
    client.session.post.return_value = response(payload)
    with pytest.raises(ValueError, match="access token"):
        client.login("user", "password")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [],
        {"status": "0"},
        {"status": False},
        {"status": 1},
        {"status": 0, "error": "private server detail"},
    ],
)
def test_api_rejects_missing_or_failed_status(payload):
    client = FortiCloudOrgClient()
    client.login(access_token="token")
    client.session = Mock()
    client.session.post.return_value = response(payload)
    with pytest.raises(ValueError) as error:
        client.post("units/create", {"name": "example"})
    assert "private server detail" not in str(error.value)
    assert client.session.post.call_count == 1


@pytest.mark.parametrize("code", [301, 302, 307])
def test_redirect_responses_are_rejected(code):
    client = FortiCloudOrgClient()
    client.login(access_token="token")
    client.session = Mock()
    client.session.post.return_value = response({"status": 0}, code)
    with pytest.raises(ValueError, match="response status"):
        client.post("units/list")


def test_tls_timeout_and_redirect_policy(monkeypatch):
    request = Mock()
    monkeypatch.setattr(requests.Session, "request", request)
    session = FortiCloudOrgSession(validate_certs=False, timeout=17)
    session.post("https://example.com", verify=True, allow_redirects=True)
    assert request.call_args.kwargs["verify"] is False
    assert request.call_args.kwargs["timeout"] == 17
    assert request.call_args.kwargs["allow_redirects"] is False
    assert session.get_adapter("https://").max_retries.total == 0


@pytest.mark.parametrize("timeout", [0, -1])
def test_invalid_timeout(timeout):
    with pytest.raises(ClientModuleFailure, match="greater than zero"):
        connection_options(ClientModule(timeout=timeout))


@pytest.mark.parametrize(
    "params",
    [
        dict(forticloud_access_token="token"),
        dict(forticloud_username=None),
        dict(forticloud_password=None),
    ],
)
def test_ambiguous_or_incomplete_credentials(params):
    with pytest.raises(ClientModuleFailure):
        connection_options(ClientModule(**params))


def test_valid_external_token():
    assert connection_options(
        ClientModule(
            forticloud_username=None,
            forticloud_password=None,
            forticloud_access_token="token",
        )
    )


@pytest.mark.parametrize("code", [401, 403, 429, 500])
def test_http_error_does_not_echo_server_body_or_retry(code):
    client = FortiCloudOrgClient()
    client.login(access_token="sensitive-token")
    r = requests.Response()
    r.status_code = code
    r._content = b"sensitive server response"
    client.session = Mock()
    client.session.post.return_value = r
    with pytest.raises(requests.HTTPError) as captured:
        client.post("accounts/delete", {"accountId": 123})
    with pytest.raises(ClientModuleFailure) as failure:
        fail_request(ClientModule(), captured.value)
    assert str(code) in str(failure.value)
    assert "sensitive" not in str(failure.value)
    assert client.session.post.call_count == 1


def test_fixed_api_host_and_default_tls_policy(monkeypatch):
    client = FortiCloudOrgClient()
    assert client.host == "support.fortinet.com"
    assert "forticloud_host" not in common_argument_spec()
    assert connection_options(ClientModule()) == dict(validate_certs=True, timeout=30)
    request = Mock()
    monkeypatch.setattr(requests.Session, "request", request)
    client.session.post(
        "https://support.fortinet.com/ES/api/organization/v1/units/list"
    )
    assert request.call_args.kwargs["verify"] is True
    assert request.call_args.kwargs["timeout"] == 30


@pytest.mark.parametrize("status", [0, 1, 2])
def test_registration_results_preserve_outcomes_without_secret_fields(status):
    client = FortiCloudOrgClient()
    client.service = "registration"
    client.api_version = "v3"
    client.login(access_token="oauth-secret")
    client.session = Mock()
    client.session.post.return_value = response(
        {
            "status": status,
            "token": "oauth-secret",
            "assets": [
                {
                    "serialNumber": "FGT123",
                    "status": status,
                    "message": "Registration outcome",
                    "licenseFile": "private-license",
                    "licenseKey": "private-key",
                    "cloudKey": "private-cloud-key",
                    "nested": {"access_token": "oauth-secret"},
                }
            ],
        }
    )
    result = client.post("products/register")
    assert result == {
        "status": status,
        "assets": [
            {
                "serialNumber": "FGT123",
                "status": status,
                "message": "Registration outcome",
                "nested": {},
            }
        ],
    }


def test_license_download_preserves_file_but_removes_other_secrets():
    client = FortiCloudOrgClient()
    client.login(access_token="oauth-secret")
    client.session = Mock()
    client.session.post.return_value = response(
        {
            "status": 0,
            "licenseFile": "exact oauth-secret license content",
            "licenseKey": "private-key",
            "token": "oauth-secret",
        }
    )
    assert client.post("licenses/download") == {
        "status": 0,
        "licenseFile": "exact oauth-secret license content",
    }


def test_http_400_preserves_registration_messages_and_masks_secrets():
    client = FortiCloudOrgClient()
    client.login(access_token="private-oauth")
    client.session = Mock()
    response_body = {
        "status": 2,
        "token": "private-oauth",
        "message": "Failed",
        "error": {"errorCode": 301, "message": "Failed"},
        "cloudKey": "private-cloud-key",
        "assets": [
            {
                "message": "Product already registered, but no contract associated with request. private-oauth private-cloud-key"
            }
        ],
    }
    import json

    response = requests.Response()
    response.status_code = 400
    response._content = json.dumps(response_body).encode()
    client.session.post.return_value = response
    with pytest.raises(requests.HTTPError) as captured:
        client.post("products/register")
    assert captured.value.api_details["api_status"] == 2
    assert captured.value.api_details["api_error_code"] == 301
    with pytest.raises(ClientModuleFailure) as failure:
        fail_request(ClientModule(), captured.value)
    assert "Product already registered, but no contract" in str(failure.value)
    assert "private-oauth" not in str(failure.value)
    assert "private-cloud-key" not in str(failure.value)
    assert client.session.post.call_count == 1


PREFIX = "ansible_collections.netauto.forticloud.plugins.modules."
NAMES = ["organization_unit", "account", "contract", "license", "product"]


class ModuleFailure(Exception):
    pass


class ModuleExit(BaseException):
    def __init__(self, result):
        self.result = result


class Module:
    def __init__(self, check=False, **params):
        self.check_mode = check
        self.params = params

    def fail_json(self, **result):
        raise ModuleFailure(result["msg"])

    def exit_json(self, **result):
        raise ModuleExit(result)


def unit_module(check=False, **params):
    return Module(
        check,
        **(
            dict(
                state="present",
                unit_id=None,
                parent_id=123,
                name="Customer",
                description=None,
                name_match="exact",
                case_sensitive=True,
            )
            | params
        ),
    )


def account_module(check=False, **params):
    account = importlib.import_module(PREFIX + "account")
    fields = dict.fromkeys(account.CREATE_FIELDS)
    fields.update(
        state="present",
        account_id=None,
        account_ids=None,
        destination_parent_id=None,
        parent_id=123,
        company="Customer",
    )
    fields.update(params)
    return Module(check, **fields)


@pytest.mark.parametrize("check", [True, False])
def test_ou_create_exact_match_and_optional_description(check):
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        {"id": 9, "name": "Customer extra", "parentId": 123},
        {"id": 8, "name": "Customer", "parentId": 456},
    ]
    client.create_unit.return_value = {"organizationUnits": {"orgUnits": [{"id": 222}]}}
    result = mod.execute(unit_module(check=check), client)
    assert result["changed"]
    assert result["unit_id"] == (None if check else 222)
    if check:
        client.create_unit.assert_not_called()
    else:
        client.create_unit.assert_called_once_with(
            {"parentId": 123, "name": "Customer"}
        )


def test_ou_idempotent_preserves_description():
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        {"id": 222, "name": "Customer", "parentId": 123, "desc": "keep me"}
    ]
    result = mod.execute(unit_module(), client)
    assert result["changed"] is False
    client.update_unit.assert_not_called()


@pytest.mark.parametrize("check", [True, False])
def test_ou_update_by_id_can_clear_description(check):
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        {"id": 222, "name": "Old", "parentId": 123, "desc": "old"}
    ]
    result = mod.execute(
        unit_module(check, unit_id=222, name="New", description=""), client
    )
    assert result["changed"]
    if check:
        client.update_unit.assert_not_called()
    else:
        client.update_unit.assert_called_once_with(
            {"id": 222, "name": "New", "desc": ""}
        )


@pytest.mark.parametrize("check", [True, False])
def test_ou_delete_and_already_absent(check):
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [{"id": 222}]
    assert mod.execute(unit_module(check, state="absent", unit_id=222), client)[
        "changed"
    ]
    if check:
        client.delete_unit.assert_not_called()
    else:
        client.delete_unit.assert_called_once_with(222)
    client.list_units.return_value = []
    assert not mod.execute(unit_module(state="absent", unit_id=222), client)["changed"]


def test_ou_duplicate_matches_fail_without_write():
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        dict(id=i, name="Customer", parentId=123) for i in [1, 2]
    ]
    with pytest.raises(ModuleFailure, match="Multiple OUs"):
        mod.execute(unit_module(), client)
    client.create_unit.assert_not_called()
    client.update_unit.assert_not_called()


def test_ou_move_is_not_supported():
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [dict(id=222, name="Customer", parentId=456)]
    with pytest.raises(ModuleFailure, match="Moving OUs"):
        mod.execute(unit_module(unit_id=222), client)
    client.update_unit.assert_not_called()


@pytest.mark.parametrize("resource", ["organization_unit", "account"])
def test_missing_explicit_id_never_creates_replacement(resource):
    mod = importlib.import_module(PREFIX + resource)
    client = Mock()
    client.list_units.return_value = []
    client.list_accounts.return_value = []
    module = (
        unit_module(unit_id=999)
        if resource == "organization_unit"
        else account_module(account_id=999)
    )
    with pytest.raises(ModuleFailure, match="refusing to create"):
        mod.execute(module, client)
    client.create_unit.assert_not_called()
    client.create_account.assert_not_called()


@pytest.mark.parametrize("check", [True, False])
def test_account_create_maps_contract_fields_and_generated_email(check):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = []
    client.create_account.return_value = {
        "organizationUnits": {"accounts": {"id": 12345}}
    }
    module = account_module(
        check,
        first_name="Master",
        last_name="User",
        address="Street",
        city="Zurich",
        account_state="ZH",
        country_id=756,
        postal_code="8000",
        phone="+41 441234567",
        is_government=False,
    )
    result = mod.execute(module, client)
    assert result["changed"]
    assert result["account_id"] == (None if check else 12345)
    if check:
        client.create_account.assert_not_called()
    else:
        payload = client.create_account.call_args.args[0]
        assert payload["state"] == "ZH"
        assert payload["firstName"] == "Master"
        assert payload["countryId"] == 756
        assert payload["isGovernment"] is False
        assert "email" not in payload
        assert "title" not in payload


def test_account_reuse_needs_no_create_fields():
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = [
        dict(id=12345, parentId=123, company="Customer")
    ]
    assert mod.execute(account_module(), client) == dict(
        changed=False, account_id=12345, result={}
    )
    client.create_account.assert_not_called()


def test_account_duplicate_company_is_ambiguous():
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = [
        dict(id=i, parentId=123, company="Customer") for i in [1, 2]
    ]
    with pytest.raises(ModuleFailure, match="Multiple accounts"):
        mod.execute(account_module(), client)
    client.create_account.assert_not_called()


def test_account_creation_validates_required_fields():
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = []
    with pytest.raises(ModuleFailure, match="Account creation requires"):
        mod.execute(account_module(), client)
    client.create_account.assert_not_called()


@pytest.mark.parametrize("check", [True, False])
def test_account_delete_and_absent(check):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = [dict(id=12345)]
    module = account_module(check, state="absent", account_id=12345)
    assert mod.execute(module, client)["changed"]
    if check:
        client.delete_account.assert_not_called()
    else:
        client.delete_account.assert_called_once_with(12345)
    client.list_accounts.return_value = []
    assert not mod.execute(module, client)["changed"]


@pytest.mark.parametrize("check", [True, False])
def test_account_move_only_changes_accounts_outside_target(check):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.get_account.side_effect = [
        dict(id=1, parentId=150),
        dict(id=2, parentId=123),
    ]
    result = mod.execute(
        account_module(
            check, state="move", account_ids=[1, 2, 2], destination_parent_id=150
        ),
        client,
    )
    assert result["changed"]
    assert result["account_ids"] == [2]
    if check:
        client.move_accounts.assert_not_called()
    else:
        client.move_accounts.assert_called_once_with(150, [2])


def test_account_move_is_idempotent_and_validates_all_before_write():
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.get_account.return_value = dict(id=1, parentId=150)
    assert not mod.execute(
        account_module(state="move", account_ids=[1], destination_parent_id=150), client
    )["changed"]
    client.get_account.side_effect = [dict(id=1, parentId=123), None]
    with pytest.raises(ModuleFailure, match="no accounts were moved"):
        mod.execute(
            account_module(state="move", account_ids=[1, 2], destination_parent_id=150),
            client,
        )
    client.move_accounts.assert_not_called()
    with pytest.raises(ModuleFailure, match="must not be empty"):
        mod.execute(
            account_module(state="move", account_ids=[], destination_parent_id=150),
            client,
        )


@pytest.mark.parametrize(
    "name,method,args,endpoint,payload",
    [
        (
            "organization_unit",
            "list_units",
            (0, "OU"),
            "units/list",
            {"parentId": 0, "name": "OU"},
        ),
        (
            "organization_unit",
            "create_unit",
            ({"parentId": 123, "name": "OU"},),
            "units/create",
            {"parentId": 123, "name": "OU"},
        ),
        (
            "organization_unit",
            "update_unit",
            ({"id": 222, "name": "New"},),
            "units/update",
            {"id": 222, "name": "New"},
        ),
        ("organization_unit", "delete_unit", (222,), "units/delete", {"id": 222}),
        (
            "account",
            "list_accounts",
            ({"parentId": 123, "accountId": 12345},),
            "accounts/list",
            {"parentId": 123, "accountId": 12345},
        ),
        (
            "account",
            "get_common_data",
            (),
            "accounts/getcommondata",
            None,
        ),
        (
            "account",
            "create_account",
            ({"company": "Customer"},),
            "accounts/create",
            {"company": "Customer"},
        ),
        (
            "account",
            "move_accounts",
            (150, [12345]),
            "accounts/move",
            {"destinationParentId": 150, "accountIds": [12345]},
        ),
        (
            "account",
            "delete_account",
            (12345,),
            "accounts/delete",
            {"accountId": 12345},
        ),
    ],
)
def test_endpoint_and_payload_contract(name, method, args, endpoint, payload):
    mod = importlib.import_module(PREFIX + name)
    client = mod.FortiCloudOrg()
    client.post = Mock(
        return_value={
            "status": 0,
            "accounts": [],
            "organizationUnits": {"orgUnits": []},
        }
    )
    getattr(client, method)(*args)
    if payload is None:
        client.post.assert_called_once_with(endpoint)
    else:
        client.post.assert_called_once_with(endpoint, payload)
    assert client.service == ("iam" if name.startswith("account") else "organization")


@pytest.mark.parametrize("name", NAMES)
@pytest.mark.parametrize("failure", [False, True])
def test_module_main_always_closes_session(monkeypatch, name, failure):
    mod = importlib.import_module(PREFIX + name)

    def create_module(**kwargs):
        params = {k: v.get("default") for k, v in kwargs["argument_spec"].items()}
        params.update(
            forticloud_access_token="private-token",
            unit_id=222,
            account_id=12345,
            parent_id=123,
            serial_number="FGTTEST123" if name == "product" else None,
            name="Customer",
        )
        return Module(**params)

    monkeypatch.setattr(mod, "AnsibleModule", create_module)
    client = Mock()
    monkeypatch.setattr(mod, "FortiCloudOrg", Mock(return_value=client))
    execute = Mock(return_value={"changed": False, "result": {}})
    if failure:
        execute.side_effect = requests.ConnectionError("sensitive details")
    monkeypatch.setattr(mod, "execute", execute)
    if failure:
        with pytest.raises(ModuleFailure, match="HTTP unavailable"):
            mod.main()
    else:
        with pytest.raises(ModuleExit) as result:
            mod.main()
        assert result.value.result["changed"] is False
    client.logout.assert_called_once()
    client.login.assert_called_once_with(
        username=None, password=None, client_id=None, access_token="private-token"
    )


@pytest.mark.parametrize("check", [False, True])
def test_account_lookup_intersects_filters_and_exact_company(check):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = [
        dict(id=1, company="Customer"),
        dict(id=2, company="Customer extra"),
    ]
    result = mod.execute(account_module(check, state="lookup", account_id=1), client)
    assert result == dict(
        changed=False,
        account_id=1,
        result=dict(accounts=[dict(id=1, company="Customer")]),
    )
    client.list_accounts.assert_called_once_with(dict(parentId=123, accountId=1))
    client.create_account.assert_not_called()
    client.delete_account.assert_not_called()
    client.move_accounts.assert_not_called()


@pytest.mark.parametrize("accounts", [[], [dict(id=1), dict(id=2)]])
def test_account_lookup_without_unique_match_returns_null_id(accounts):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.list_accounts.return_value = accounts
    result = mod.execute(account_module(state="lookup", company=None), client)
    assert result["account_id"] is None
    assert result["result"]["accounts"] == accounts
    assert result["changed"] is False


@pytest.mark.parametrize("check", [False, True])
def test_account_common_data_requires_no_resource_lookup(check):
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.get_common_data.return_value = {
        "status": 0,
        "organizationUnits": {"countries": []},
    }
    result = mod.execute(
        account_module(check, state="common_data", parent_id=None, company=None), client
    )
    assert result == dict(changed=False, result=client.get_common_data.return_value)
    client.list_accounts.assert_not_called()


@pytest.mark.parametrize("unit_id,expected", [(None, None), (222, 222), (999, None)])
def test_ou_lookup_optional_filters_and_identifier(unit_id, expected):
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        dict(id=222, name="Customer"),
        dict(id=333, name="Customer"),
    ]
    result = mod.execute(unit_module(state="lookup", unit_id=unit_id), client)
    assert result["changed"] is False
    assert result["unit_id"] == expected
    client.list_units.assert_called_once_with(parent_id=123)
    client.create_unit.assert_not_called()
    client.update_unit.assert_not_called()
    client.delete_unit.assert_not_called()
    assert len(result["result"]["organizationUnits"]["orgUnits"]) == (
        2 if unit_id is None else int(unit_id == 222)
    )


def test_ou_lookup_all_units_needs_no_name_or_parent():
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = []
    result = mod.execute(unit_module(state="lookup", parent_id=None, name=None), client)
    assert not result["changed"]
    client.list_units.assert_called_once_with(parent_id=None)


def test_account_move_accepts_single_account_identifier():
    mod = importlib.import_module(PREFIX + "account")
    client = Mock()
    client.get_account.return_value = dict(id=12345, parentId=123)
    result = mod.execute(
        account_module(state="move", account_id=12345, destination_parent_id=150),
        client,
    )
    assert result["account_ids"] == [12345]
    client.move_accounts.assert_called_once_with(150, [12345])


@pytest.mark.parametrize(
    "params,match",
    [
        (dict(state="move", account_id=1), "destination_parent_id"),
        (dict(state="move", destination_parent_id=150), "nonempty"),
        (
            dict(
                state="move", account_id=1, account_ids=[1], destination_parent_id=150
            ),
            "not both",
        ),
        (dict(state="move", account_ids=[], destination_parent_id=150), "nonempty"),
        (dict(state="lookup", parent_id=None, company=None), "account_id or parent_id"),
        (dict(state="present", account_ids=[1]), "only valid"),
        (dict(state="absent", account_id=1, destination_parent_id=150), "only valid"),
    ],
)
def test_action_validation(params, match):
    mod = importlib.import_module(PREFIX + "account")
    with pytest.raises(ModuleFailure, match=match):
        mod.validate_parameters(account_module(**params))


@pytest.mark.parametrize(
    "params",
    [
        dict(state="common_data", parent_id=None, company=None),
        dict(state="lookup", parent_id=123, company=None),
        dict(state="lookup", parent_id=None, account_id=12345),
        dict(state="move", account_ids=[1], destination_parent_id=150),
        dict(state="move", account_id=1, destination_parent_id=150),
    ],
)
def test_action_validation_accepts_supported_modes(params):
    mod = importlib.import_module(PREFIX + "account")
    mod.validate_parameters(account_module(**params))


def test_ou_empty_name_is_rejected_before_connecting(monkeypatch):
    mod = importlib.import_module(PREFIX + "organization_unit")
    monkeypatch.setattr(mod, "AnsibleModule", lambda **kwargs: unit_module(name=""))
    client = Mock()
    monkeypatch.setattr(mod, "FortiCloudOrg", client)
    with pytest.raises(ModuleFailure, match="name must not be empty"):
        mod.main()
    client.assert_not_called()


def asset_module(monkeypatch, name, check=False, **params):
    """
    Use the real public defaults rather than maintaining a second spec.
    """
    mod = importlib.import_module(PREFIX + name)
    captured = {}

    class Capture(BaseException):
        pass

    def constructor(**kwargs):
        captured.update(
            {
                key: value.get("default")
                for (key, value) in kwargs["argument_spec"].items()
            }
        )
        raise Capture

    with monkeypatch.context() as patch:
        patch.setattr(mod, "AnsibleModule", constructor)
        with pytest.raises(Capture):
            mod.main()
    captured.update(params)
    return Module(check, **captured)


@pytest.mark.parametrize(
    "name,field,target",
    [
        ("contract", "contract_number", "contractNumber"),
        ("license", "license_number", "licenseNumber"),
        ("product", "serial_pattern", "serialNumber"),
    ],
)
def test_lookup_maps_asset_filters(monkeypatch, name, field, target):
    mod = importlib.import_module(PREFIX + name)
    client = Mock()
    method = getattr(
        client,
        "list_"
        + {"contract": "contracts", "license": "licenses", "product": "products"}[name],
    )
    method.return_value = {"status": 0}
    m = asset_module(
        monkeypatch,
        name,
        **{field: "VALUE"},
        account_id=0,
        registration_status="Pending",
    )
    mod.validate_parameters(m)
    result = mod.execute(m, client)
    assert result["changed"] is False
    method.assert_called_once_with(
        {target: "VALUE", "accountId": 0, "status": "Pending"}
    )


def test_asset_oauth_audience_version_and_token_redaction():
    client = AssetManagementClient()
    client.session = Mock()
    auth = Mock(status_code=200)
    auth.json.return_value = {"access_token": "private-oauth"}
    api = Mock(status_code=200)
    api.json.return_value = {
        "status": 0,
        "contracts": [],
        "token": "private-oauth",
        "refresh_token": "private-refresh",
        "access_token": "private-access",
    }
    client.session.post.side_effect = [auth, api]
    client.login("api-user", "password")
    assert (
        client.session.post.call_args.kwargs["json"]["client_id"] == "assetmanagement"
    )
    result = client.post("contracts/list")
    assert result == {"status": 0, "contracts": []}
    assert (
        client.session.post.call_args.args[0]
        == "https://support.fortinet.com/ES/api/registration/v3/contracts/list"
    )
    assert (
        client.session.post.call_args.kwargs["headers"]["Authorization"]
        == "Bearer private-oauth"
    )


@pytest.mark.parametrize("check", [False, True])
def test_license_registration_preserves_false_and_skips_write_in_check(
    monkeypatch, check
):
    mod = importlib.import_module(PREFIX + "license")
    m = asset_module(
        monkeypatch,
        "license",
        check,
        state="register",
        license_registration_code="VAULT-CODE",
        account_id=123,
        is_government=False,
    )
    mod.validate_parameters(m)
    client = Mock()
    assert mod.execute(m, client)["changed"]
    if check:
        client.register_license.assert_not_called()
    else:
        client.register_license.assert_called_once_with(
            dict(
                licenseRegistrationCode="VAULT-CODE", accountId=123, isGovernment=False
            )
        )
    client.list_licenses.assert_not_called()


def test_license_download_is_read_only_and_preserves_contents(monkeypatch):
    mod = importlib.import_module(PREFIX + "license")
    m = asset_module(
        monkeypatch, "license", True, state="download", serial_number="SERIAL"
    )
    mod.validate_parameters(m)
    client = Mock()
    client.download_license.return_value = dict(
        status=0, licenseFile="opaque license content"
    )
    assert mod.execute(m, client) == dict(
        changed=False, result=client.download_license.return_value
    )
    client.download_license.assert_called_once_with("SERIAL")


@pytest.mark.parametrize("check", [False, True])
def test_product_registration_nested_payload_contract(monkeypatch, check):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch,
        "product",
        check,
        action="register",
        account_id=123,
        registration_units=[
            dict(
                serial_number="SERIAL",
                asset_group_ids="[6,12]",
                cloud_key="SECRET",
                is_government=False,
                location={"ref": "#/locations/0"},
            )
        ],
        locations=[dict(city="Zurich", country_code="CH", state_or_province="ZH")],
    )
    mod.validate_parameters(m)
    client = Mock()
    assert mod.execute(m, client)["changed"]
    if check:
        client.register_products.assert_not_called()
    else:
        client.register_products.assert_called_once_with(
            dict(
                accountId=123,
                registrationUnits=[
                    dict(
                        serialNumber="SERIAL",
                        assetGroupIds="[6,12]",
                        cloudKey="SECRET",
                        isGovernment=False,
                        location={"ref": "#/locations/0"},
                    )
                ],
                locations=[dict(city="Zurich", countryCode="CH", stateOrProvince="ZH")],
            )
        )
    client.get_details.assert_not_called()


@pytest.mark.parametrize(
    "state,params,current,write,args",
    [
        (
            "modify",
            dict(description="new"),
            dict(description="old"),
            "update_description",
            ("SERIAL", "new"),
        ),
        (
            "modify",
            dict(description=""),
            dict(description="old"),
            "update_description",
            ("SERIAL", ""),
        ),
        (
            "modify",
            dict(location={"city": "Zurich", "country_code": "CH"}),
            dict(location=None),
            "update_location",
            ("SERIAL", {"city": "Zurich", "countryCode": "CH"}),
        ),
        (
            "modify",
            dict(clear_location=True),
            dict(location={"city": "Zurich"}),
            "update_location",
            ("SERIAL", None),
        ),
    ],
)
@pytest.mark.parametrize("check", [False, True])
def test_product_single_mutations(
    monkeypatch, state, params, current, write, args, check
):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch, "product", check, action=state, serial_number="SERIAL", **params
    )
    mod.validate_parameters(m)
    client = Mock()
    client.get_details.return_value = {"assetDetails": current}
    assert mod.execute(m, client)["changed"]
    if check:
        getattr(client, write).assert_not_called()
    else:
        getattr(client, write).assert_called_once_with(*args)


@pytest.mark.parametrize(
    "state,params,current",
    [
        ("modify", dict(description="same"), dict(description="same")),
        ("modify", dict(clear_location=True), dict(location=None)),
        (
            "modify",
            dict(location={"city": "Zurich"}),
            dict(location={"city": "Zurich", "addressId": 1}),
        ),
    ],
)
def test_product_single_mutations_are_idempotent(monkeypatch, state, params, current):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch, "product", action=state, serial_number="SERIAL", **params
    )
    client = Mock()
    client.get_details.return_value = {"assetDetails": current}
    assert not mod.execute(m, client)["changed"]
    client.update_description.assert_not_called()
    client.update_location.assert_not_called()


@pytest.mark.parametrize(
    "state,params,details,method,args",
    [
        (
            "decommission",
            {},
            [dict(isDecommissioned=True), dict(isDecommissioned=False)],
            "decommission_products",
            (["B"],),
        )
    ],
)
@pytest.mark.parametrize("check", [False, True])
def test_batch_actions_preflight_skip_unchanged_and_deduplicate(
    monkeypatch, state, params, details, method, args, check
):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch,
        "product",
        check,
        action=state,
        serial_numbers=["A", "B", "B"],
        **params,
    )
    mod.validate_parameters(m)
    client = Mock()
    client.get_details.side_effect = [dict(assetDetails=d) for d in details]
    result = mod.execute(m, client)
    assert result["changed"] and result["serial_numbers"] == ["B"]
    assert client.get_details.call_count == 2
    if check:
        getattr(client, method).assert_not_called()
    else:
        getattr(client, method).assert_called_once_with(*args)


@pytest.mark.parametrize(
    "state,params,current", [("decommission", {}, dict(isDecommissioned=True))]
)
def test_batch_actions_are_idempotent(monkeypatch, state, params, current):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch, "product", action=state, serial_numbers=["A"], **params
    )
    client = Mock()
    client.get_details.return_value = dict(assetDetails=current)
    result = mod.execute(m, client)
    assert not result["changed"] and (not result["serial_numbers"])
    client.move_folder.assert_not_called()
    client.decommission_products.assert_not_called()
    client.transfer_products.assert_not_called()


@pytest.mark.parametrize(
    "name,params,match",
    [
        ("license", dict(state="register"), "license_registration_code"),
        ("license", dict(state="download"), "serial_number"),
        (
            "product",
            dict(action="lookup"),
            "serial_number, serial_pattern or expire_before",
        ),
        ("product", dict(action="lookup", expire_before="invalid"), "ISO 8601"),
        ("product", dict(action="lookup"), "serial_number"),
        ("product", dict(action="modify", serial_number="A"), "modify requires"),
        ("product", dict(action="modify", serial_number="A"), "modify requires"),
        (
            "product",
            dict(
                action="modify",
                serial_number="A",
                location={"city": "X"},
                clear_location=True,
            ),
            "mutually exclusive",
        ),
        ("product", dict(action="decommission", serial_numbers=[]), "nonempty"),
        ("product", dict(action="register"), "registration_units"),
        (
            "product",
            dict(
                action="register",
                registration_units=[{"serial_number": "A"}, {"serial_number": "A"}],
            ),
            "unique",
        ),
        (
            "product",
            dict(
                action="register",
                registration_units=[
                    {"serial_number": "A", "location": {"ref": "#/locations/0"}}
                ],
            ),
            "existing locations",
        ),
        (
            "product",
            dict(
                action="register",
                registration_units=[{"serial_number": "A", "asset_group_ids": "bad"}],
            ),
            "JSON array",
        ),
        (
            "product",
            dict(
                action="register",
                registration_units=[
                    {"serial_number": "A", "asset_group_ids": "[true]"}
                ],
            ),
            "JSON array",
        ),
    ],
)
def test_invalid_actions_are_rejected_before_network(monkeypatch, name, params, match):
    mod = importlib.import_module(PREFIX + name)
    with pytest.raises(ModuleFailure, match=match):
        mod.validate_parameters(asset_module(monkeypatch, name, **params))


@pytest.mark.parametrize(
    "name,method,args,endpoint,payload,response",
    [
        (
            "contract",
            "list_contracts",
            ({"accountId": 1},),
            "contracts/list",
            {"accountId": 1},
            {"contracts": []},
        ),
        ("license", "list_licenses", ({},), "licenses/list", {}, {"licenses": []}),
        (
            "license",
            "register_license",
            ({"licenseRegistrationCode": "SECRET"},),
            "licenses/register",
            {"licenseRegistrationCode": "SECRET"},
            {},
        ),
        (
            "license",
            "download_license",
            ("A",),
            "licenses/download",
            {"serialNumber": "A"},
            {"licenseFile": "content"},
        ),
        (
            "product",
            "list_products",
            ({"serialNumber": "A"},),
            "products/list",
            {"serialNumber": "A"},
            {"assets": []},
        ),
        (
            "product",
            "get_details",
            ("A",),
            "products/details",
            {"serialNumber": "A"},
            {"assetDetails": {"serialNumber": "A"}},
        ),
        (
            "product",
            "register_products",
            ({"registrationUnits": []},),
            "products/register",
            {"registrationUnits": []},
            {},
        ),
        (
            "product",
            "update_description",
            ("A", ""),
            "products/description",
            {"serialNumber": "A", "description": ""},
            {},
        ),
        (
            "product",
            "update_location",
            ("A", None),
            "products/location",
            {"serialNumber": "A", "location": None},
            {},
        ),
        (
            "product",
            "decommission_products",
            (["A"],),
            "products/decommission",
            {"serialNumbers": ["A"]},
            {},
        ),
    ],
)
def test_asset_endpoint_contracts(name, method, args, endpoint, payload, response):
    mod = importlib.import_module(PREFIX + name)
    client = mod.FortiCloudOrg()
    client.post = Mock(return_value={"status": 0, **response})
    getattr(client, method)(*args)
    client.post.assert_called_once_with(endpoint, payload)
    assert client.service == "registration" and client.api_version == "v3"


@pytest.mark.parametrize(
    "name,method,args,response",
    [
        ("contract", "list_contracts", ({},), {"contracts": None}),
        ("license", "list_licenses", ({},), {"licenses": {}}),
        ("license", "download_license", ("A",), {"licenseFile": None}),
        ("product", "list_products", ({},), {"assets": None}),
        ("product", "get_details", ("A",), {"assetDetails": {"serialNumber": "B"}}),
    ],
)
def test_malformed_asset_responses_are_rejected(name, method, args, response):
    mod = importlib.import_module(PREFIX + name)
    client = mod.FortiCloudOrg()
    client.post = Mock(return_value=response)
    with pytest.raises(ValueError):
        getattr(client, method)(*args)


@pytest.mark.parametrize(
    "mode,name,expected",
    [
        ("exact", "Customer", [1]),
        ("contains", "Customer", [1, 2, 3]),
        ("startswith", "Customer", [1, 2]),
        ("endswith", "Customer", [1, 3]),
        ("exact", "customer", []),
        ("contains", ".*", []),
        ("contains", "", [1, 2, 3, 4]),
    ],
)
def test_ou_name_matching_is_literal_and_deterministic(mode, name, expected):
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        dict(id=1, name="Customer"),
        dict(id=2, name="Customer East"),
        dict(id=3, name="West Customer"),
        dict(id=4, name="Other"),
    ]
    result = mod.execute(
        unit_module(state="lookup", name=name, name_match=mode), client
    )
    assert [
        u["id"] for u in result["result"]["organizationUnits"]["orgUnits"]
    ] == expected
    client.list_units.assert_called_once_with(parent_id=123)
    assert result["unit_id"] == (expected[0] if len(expected) == 1 else None)
    assert not result["changed"]


def test_ou_name_matching_casefold_and_intersection_with_id():
    mod = importlib.import_module(PREFIX + "organization_unit")
    client = Mock()
    client.list_units.return_value = [
        dict(id=1, name="CUSTOMER"),
        dict(id=2, name="Customer East"),
    ]
    result = mod.execute(
        unit_module(
            state="lookup",
            name="customer",
            name_match="contains",
            case_sensitive=False,
            unit_id=2,
        ),
        client,
    )
    assert result["unit_id"] == 2
    assert mod.matches_name("Straße", "STRASSE", "exact", False)


def test_empty_location_with_ansible_nested_defaults_is_rejected(monkeypatch):
    mod = importlib.import_module(PREFIX + "product")
    module = asset_module(
        monkeypatch,
        "product",
        action="modify",
        serial_number="A",
        location={field: None for field in mod.LOCATION_FIELDS},
    )
    with pytest.raises(ModuleFailure, match="location or clear_location"):
        mod.validate_parameters(module)


@pytest.mark.parametrize("count", [1, 10, 11])
def test_product_registration_batch_limit_before_authentication(monkeypatch, count):
    mod = importlib.import_module(PREFIX + "product")
    module = asset_module(
        monkeypatch,
        "product",
        action="register",
        registration_units=[{"serial_number": f"SERIAL-{i}"} for i in range(count)],
    )
    if count > 10:
        with pytest.raises(ModuleFailure, match="at most 10"):
            mod.validate_parameters(module)
    else:
        mod.validate_parameters(module)


@pytest.mark.parametrize("status,changed", [(1, True), (2, False)])
def test_registration_outcomes_preserve_results_and_changed(
    monkeypatch, status, changed
):
    mod = importlib.import_module(PREFIX + "product")
    module = asset_module(
        monkeypatch,
        "product",
        action="register",
        registration_units=[{"serial_number": "SERIAL"}],
    )
    result = {
        "status": status,
        "assets": [{"serialNumber": "SERIAL"}] if status == 1 else [],
        "message": "Registration outcome",
    }
    client = Mock()
    client.register_products.return_value = result
    failures = []

    def fail_json(**values):
        failures.append(values)
        raise ModuleFailure(values["msg"])

    module.fail_json = fail_json
    with pytest.raises(ModuleFailure):
        mod.execute(module, client)
    assert failures[0]["changed"] is changed
    assert failures[0]["result"] == result
    client.register_products.assert_called_once()


@pytest.mark.parametrize(
    "action,status,error,allowed",
    [
        ("products/register", 0, "per-unit information", True),
        ("products/register", 1, "unit failure", True),
        ("products/register", 2, "all failed", True),
        ("products/register", -10, "rate limit", False),
        ("products/register", -11, "hourly limit", False),
        ("products/register", -12, "request already processing", False),
        ("products/register", -30, "error quota", False),
        ("products/list", 1, None, False),
        ("licenses/register", 1, None, False),
    ],
)
def test_registration_status_handling_is_endpoint_specific(
    action, status, error, allowed
):
    client = AssetManagementClient()
    client.api_token = "PRIVATE"
    client.session = Mock()
    response = Mock(status_code=200)
    response.json.return_value = {"status": status, "error": error, "token": "PRIVATE"}
    client.session.post.return_value = response
    if allowed:
        result = client.post(action, {})
        assert result["status"] == status
        assert "token" not in result
    else:
        with pytest.raises(ValueError, match="API operation failed"):
            client.post(action, {})
    client.session.post.assert_called_once()


@pytest.mark.parametrize("account_id,valid", [(None, True), (123, True), (999, False)])
def test_exact_product_lookup_returns_full_details(monkeypatch, account_id, valid):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch,
        "product",
        action="lookup",
        serial_number="A",
        account_id=account_id,
    )
    mod.validate_parameters(m)
    client = Mock()
    client.get_details.return_value = {
        "assetDetails": {"serialNumber": "A", "accountId": 123}
    }
    if valid:
        assert mod.execute(m, client) == dict(
            changed=False, result=client.get_details.return_value
        )
    else:
        with pytest.raises(ModuleFailure, match="does not belong"):
            mod.execute(m, client)
    client.get_details.assert_called_once_with("A")
    client.list_products.assert_not_called()


@pytest.mark.parametrize(
    "params",
    [
        dict(serial_number="A", serial_pattern="A"),
        dict(serial_number="A", expire_before="2027-01-01"),
        dict(serial_number="A", registration_status="Registered"),
        dict(serial_number="A", product_model="FortiGate"),
    ],
)
def test_exact_lookup_rejects_search_filters(monkeypatch, params):
    mod = importlib.import_module(PREFIX + "product")
    with pytest.raises(ModuleFailure, match="one exact product"):
        mod.validate_parameters(
            asset_module(monkeypatch, "product", action="lookup", **params)
        )


@pytest.mark.parametrize("check", [False, True])
def test_modify_reconciles_description_and_location_together(monkeypatch, check):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch,
        "product",
        check,
        action="modify",
        serial_number="A",
        description="new",
        location={"city": "Zurich"},
    )
    mod.validate_parameters(m)
    client = Mock()
    client.get_details.return_value = {
        "assetDetails": {"description": "old", "location": None}
    }
    client.update_description.return_value = {"status": 0}
    client.update_location.return_value = {"status": 0}
    result = mod.execute(m, client)
    assert result["changed"]
    assert result["modified_fields"] == ["description", "location"]
    if check:
        client.update_description.assert_not_called()
        client.update_location.assert_not_called()
        assert result["result"] == {}
    else:
        client.update_description.assert_called_once_with("A", "new")
        client.update_location.assert_called_once_with("A", {"city": "Zurich"})
        assert result["result"] == {
            "description": {"status": 0},
            "location": {"status": 0},
        }


def test_modify_reports_earlier_write_when_second_write_fails(monkeypatch):
    mod = importlib.import_module(PREFIX + "product")
    m = asset_module(
        monkeypatch,
        "product",
        action="modify",
        serial_number="A",
        description="new",
        clear_location=True,
    )
    client = Mock()
    client.get_details.return_value = {
        "assetDetails": {"description": "old", "location": {"city": "X"}}
    }
    client.update_description.return_value = {"status": 0}
    client.update_location.side_effect = ValueError("sensitive server detail")
    failures = []

    def fail_json(**result):
        failures.append(result)
        raise ModuleFailure(result["msg"])

    m.fail_json = fail_json
    with pytest.raises(ModuleFailure, match="not rolled back"):
        mod.execute(m, client)
    assert failures[0]["changed"] is True
    assert failures[0]["result"] == {"description": {"status": 0}}
    assert failures[0]["failed_field"] == "location"
    assert "sensitive" not in failures[0]["msg"]


@pytest.mark.parametrize(
    "action,params",
    [
        ("lookup", dict(description="forgot to select modify", serial_number="A")),
        (
            "register",
            dict(registration_units=[{"serial_number": "A"}], clear_location=True),
        ),
    ],
)
def test_action_rejects_parameters_for_other_operations(monkeypatch, action, params):
    mod = importlib.import_module(PREFIX + "product")
    with pytest.raises(ModuleFailure, match="not valid for action"):
        mod.validate_parameters(
            asset_module(monkeypatch, "product", action=action, **params)
        )


@pytest.mark.parametrize(
    "params",
    [
        dict(state="lookup", serial_number="SERIAL"),
        dict(state="lookup", license_registration_code="PRIVATE"),
        dict(state="lookup", is_government=False),
        dict(state="register", license_registration_code="PRIVATE", license_sku="SKU"),
        dict(state="download", serial_number="SERIAL", account_id=123),
        dict(
            state="download", serial_number="SERIAL", registration_status="Registered"
        ),
    ],
)
def test_license_rejects_parameters_for_other_states(monkeypatch, params):
    mod = importlib.import_module(PREFIX + "license")
    with pytest.raises(ModuleFailure, match="Parameters are not valid for state="):
        mod.validate_parameters(asset_module(monkeypatch, "license", **params))
