# Framework 16 Linux Service Pack — agent guide

This beta targets Framework Laptop 16 owners running Ubuntu 26.04 with GNOME on Wayland. Keep the installer usable on a fresh desktop and let people choose individual features.

## Start with the task

1. Read [README.md](README.md), check `git status --short --branch` and inspect the relevant module README and tests. Preserve unrelated edits. Verify dated observations against the checkout and the machine you are actually testing.
2. For installation or rollback work, read [docs/setup.md](docs/setup.md). For keyboard behavior, use [the target shortcuts](mac-input-map/keyboard/README.md) and consult [research notes](mac-input-map/keyboard/research.md) for known conflicts.
3. Maintainers may have a separate, private GitLab wiki checkout at `fw16-service-pack.wiki/`. If present, read `home.md` and the page relevant to the task. Check its branch and freshness separately. Keep the checkout excluded from Git and distribution archives. Public contributors can work from the tracked docs and tests alone.

| Task | Maintainer wiki page |
| --- | --- |
| Design, module boundaries and feature changes | `development.md` |
| VM setup, test matrix and previous results | `testing.md` |
| Physical laptop rollout and rollback | `deployment.md` |
| Synchronizing the private and public repositories | `publishing.md` |
| Versioning, licenses and release verification | `releases.md` |

## Make a focused change

- Reproduce the problem, identify the affected feature IDs and add a regression test where practical. Report what you changed, what you verified and what remains untested.
- Keep the catalog in `install.sh` aligned with `installer/descriptions.json`, the picker in `installer/menu.py` and the README table. Check single selections, module toggles and the global preset. Keep `panel-replay` and `touchpad-recovery` opt-in.
- Resolve prerequisites per feature in `installer/prepare.py` and `installer/packages.py`. Preserve existing apps, pinned download checks, separate consent for device access, and distinct reporting of failures and expected skips.
- Keep system changes and recovery in `installer/system.py`. Keep user preferences in `installer/toolset.py`, selective dconf loads and tagged tasks in `ansible/workstation.yml`. Run the verified xremap setup last. Preserve settings outside the selection and test repeat runs.
- Document user-visible changes in the relevant guide and the README's Unreleased section. Keep GPL-3.0-or-later notices on original code and preserve third-party terms.

## Verify safely

Run relevant checks from the repository root as the normal user. The last command prints the plan for all features, including the two opt-in workarounds.

```bash
git diff --check
git diff --cached --check
bash -n install.sh
python3 -B -m unittest discover -s tests
udevadm verify installer/*.rules
./install.sh --all panel-replay touchpad-recovery
```

For playbook changes, run `ansible-playbook -i localhost, --syntax-check ansible/workstation.yml` when available. Run `./install.sh --all --check` on the intended test desktop. Record missing tools and skipped coverage.

Use a disposable VM for installation tests with normal password-protected sudo and an unlocked GNOME session. Never bypass hardware detection or weaken permissions to pass a test. Separate VM results from physical boot, display, input and sleep verification. Confirm the target and authorization before applying changes, reverting snapshots or rebooting. Keep a working recovery path for boot changes.

## Collaborate and publish

- Review staged changes. Use focused commits with a short prefix such as `fix:`, `feat:`, `doc:`, `config:`, `refactor:` or `test:`. Commit, push or release only within the user's authorization.
- Keep credentials, private paths, internal URLs, raw logs, clipboard history, pairing data and personal configuration out of the project. Review patches, identities, tag metadata and assets before publication.
- Maintainers develop on private GitLab. Public GitHub has independent, sanitized history. Never push private branches or tags to GitHub, merge the histories, or mirror all refs. Transfer reviewed changes into a clean public clone, compare file trees, test and scan before publishing. Use the private publishing guide for the verified commit pair and instructions. If it is unavailable, verify the baseline with the maintainer before promotion.
- Public contributors should submit a focused pull request with reproduction steps, test evidence and any recovery implications. Leave published tags unchanged.
