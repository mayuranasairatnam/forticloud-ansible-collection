# Contributing

Thank you for helping improve the FortiCloud Organization Ansible Collection. Bug reports,
documentation corrections and focused pull requests are welcome. Follow the
[Code of Conduct](CODE_OF_CONDUCT.md) in all project discussions.

## Reporting bugs

Check existing issues before opening a new one. For a bug report, include the following.

- The collection, FortiCloud Organization, Python and Ansible Core versions you use.
- The relevant playbook and variables, without credentials
  or other sensitive information.
- Steps to reproduce the problem, expected behavior and actual behavior.
- Relevant error messages and a minimal, sanitized response example if needed.

## Suggesting changes

Open an issue before making substantial changes. Describe the use case, expected behavior and impact on existing playbooks.

## Development and testing

Fork the repository and create a branch for your change. From the collection
directory, use a virtual environment and run the tests and package build:

```sh
python3 -m venv .venv
source .venv/bin/activate
core_spec=$(awk -F"'" '/^requires_ansible:/ {print $2}' meta/runtime.yml)
python3 -m pip install "ansible-core${core_spec}" 'requests>=2.31.0,<3.0.0' \
  'pytest>=7.4' 'PyYAML>=6.0'
python3 -m pytest -q tests/unit
python3 tools/check_collection.py
```

The unit tests use mocked FortiCloud Organization connections. The collection check builds
and installs the archive, loads module documentation and syntax-checks the
example playbooks without contacting the cloud service. Local checks do not replace
validation against the live FortiCloud Organization service. See
[Development and validation](docs/development.md) for compatibility and limitations.

### Making changes

- Follow the existing Python style and keep changes focused on one problem.
- Keep module names, parameters and return values compatible where possible.
- Preserve valid zero measurements and report missing or invalid data explicitly.
- Keep credentials and raw sensitive responses out of process arguments,
  exceptions, logs and module output.
- Add or update meaningful tests when changing behavior. Documentation-only
  changes normally need no new tests.
- Update the README when configuration, modules or behavior change.

Sources live under `plugins/modules`, with shared HTTP and authentication code
in `plugins/module_utils` and connection documentation in `plugins/doc_fragments`.
Generated collection archives and Python caches must not be committed.

## Documentation

Keep the [module reference](docs/modules.md), examples and return descriptions consistent with the implementation. Update the [README](README.md) when the setup or scope changes.

## Security and sensitive data

Remove passwords, API tokens, session cookies, serial numbers, internal host
addresses and customer information before sharing logs or API responses.

## Pull requests

Open a pull request against `main`. Explain the problem, the resulting behavior
and how you validated it. Include any compatibility impact or checks that you
could not perform. Sanitize all examples and screenshots.

GitHub Actions runs the unit tests and validates the collection build. After changes reach
`main`, CI manages release versions, tags and collection release assets. Do not create
release tags or change package versions solely for a normal contribution.

## License and Code of Conduct

Follow the [Code of Conduct](CODE_OF_CONDUCT.md) and preserve the [collection license](LICENSE).

By submitting a contribution, you agree to license it under
**GPL-2.0-or-later**, the same license as this project. You must have the rights
needed to submit it. Preserve applicable copyright and license notices, and
identify any third-party code and its license in the pull request.

AI-assisted contributions are welcome. Review and understand the submitted
code, verify its behavior and check any third-party licensing obligations.
Mention substantial AI assistance in the pull request description. Contributors
remain responsible for their submissions.
