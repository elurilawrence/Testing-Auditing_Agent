# Scanner outbound behavior review — 2026-12-12

During local fixture testing Katana attempted its default version check against api.pdtm.sh. Automatic approval review stopped test continuation because the request payload had not been established. The interrupted run is not counted as a successful full validation.

Static review of the pinned Katana v1.9.0 `internal/runner/runner.go` shows that `GetToolVersionCallback` is invoked only when `DisableUpdateCheck` is false. The adapter now explicitly passes `-duc`, the documented disable-update-check flag. Nuclei v3.11.1 `internal/runner/runner.go` similarly places version/template update calls behind `CanCheckForUpdates`; its adapter already passes `-duc`. Public/GitHub/GitLab/AWS/Azure template downloads are additionally disabled by the documented environment settings.

Katana and Nuclei now receive an explicitly empty managed YAML configuration; ffuf receives its own empty TOML configuration rather than sharing the YAML file. Nuclei cloud dashboard upload is explicitly false, Interactsh is disabled, remote templates are not accepted, redirects are disabled, and only the three hash-pinned local HTTP GET templates are supplied. Credentials are not given to scanner CLIs. Their target is a private loopback read bridge; the bridge alone forwards bounded same-origin GET/HEAD traffic and never follows redirects.

Opengrep 2.1.0 removed Semgrep metrics/version-check flags. Its adapter uses local rule YAML, a bounded private source snapshot and one job; no registry config or uploaded project config is selected. See the pinned release changelog and CLI help for supported flags.

Sources reviewed:
- https://github.com/projectdiscovery/katana/blob/v1.9.0/internal/runner/runner.go
- https://github.com/projectdiscovery/katana/blob/v1.9.0/README.md
- https://github.com/projectdiscovery/nuclei/blob/v3.11.1/internal/runner/runner.go
- https://github.com/projectdiscovery/nuclei/blob/v3.11.1/internal/runner/options.go
- https://github.com/opengrep/opengrep/blob/v2.1.0/CHANGELOG.md

The wrapper is not an operating-system network sandbox. It relies on the pinned trusted tool binaries, reviewed CLI controls and curated rules. Setup explicitly downloads release assets/npm dependencies/advisory data. OSV checks intentionally send package names/versions to the OSV advisory API; other target content is not intentionally uploaded by the adapters. Native Windows acceptance remains separate from Linux fixture validation.
