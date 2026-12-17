## Related Issue (optional)

<!-- Direct PRs for bug fixes, platform support, model adapters, tests, and docs do not require a prior issue. -->
<!-- For large features, new dependencies, or core trait changes, link the issue or Discussion if one exists (e.g., Fixes #123). -->
Issue: 

## Summary

<!-- What changed and why? Keep each PR focused on a single concern. -->

## Verification

- **Real hardware / repro** (OS, display/compositor, before vs. after result):
- **Automated checks** (`cargo fmt --all --check`, `cargo clippy --locked --all-targets -- -D warnings`, `cargo test --locked`):
- **Unverified** (anything you could not test on your machine):

## AI Assistance

<!-- AI-assisted and AI-written code is welcome. Write "None", or briefly note the tool/model used and confirm what was reviewed and tested. -->

## Checklist

- [ ] Change stays focused on a single concern; any core trait, safety-gate, or new-dependency trade-offs (including binary-size impact) are explained above.
- [ ] I ran the required local checks (`fmt`, `clippy`, `test`) and tested the changed behavior myself.
- [ ] If AI tools were used, I reviewed the full diff line by line, understand every change, and tested it per `CONTRIBUTING.md`.
- [ ] Diff contains no secrets, unrelated formatting/refactors, or license-incompatible dependencies (`MIT OR Apache-2.0`).
