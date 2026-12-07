# Changelog

## Unreleased

### Added

- `meta/argument_specs.yml` documents every role variable with types, choices and defaults, enabling `ansible-doc -r`.
- Validation in `tasks/validate.yml`: `elastic_tls_certificates` must be a list of well-formed entries (non-iterable input fails cleanly instead of crashing), with bounds checks for key sizes (RSA at least 2048 bits, host and CA keys, and the supported ECC curves), validity days, ACME settings and string fields.
- Let's Encrypt `http-01` creates the `.well-known/acme-challenge` webroot when missing, so the first run against a fresh web server no longer fails the challenge.

### Fixed

- A CA host outside the play (or `localhost`) no longer crashes `_elastic_tls_ca_os_family` with `AnsibleUndefinedVariable`; the CA host's facts are read through `hostvars` with a usable fallback.
- `elastic_tls_default_ip` no longer crashes when facts are ungathered or `default_ipv4` is absent; it falls back with a clear message.
- An interrupted ACME run retries correctly: a changed SAN list or key type is detected against the previously issued certificate, so the reissue is not skipped on the next run.
- `--check` no longer crashes at `Read the CA certificate` when `ca.key` exists without `ca.crt`.
- Molecule bring-up: `prepare.yml` selects the DHCP DNS on the default route's subnet instead of pinning `/etc/resolv.conf` to the retired `.1` gateway, and `verify.yml` quotes shell path variables and covers the `private_ca` code paths it previously skipped.
- README corrections: the documented provider values match the role (the `acme` value never existed), and the EL8 fallback claim was removed since `prepare.yml`, `defaults` and `meta` support EL9/EL10 only.
