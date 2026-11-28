# Copilot instructions

The shared instructions for every agent are in `AGENTS.md` at the repository root: read and follow them. Repository layout: `MAP.md`. Role prompts: `roles/`.

## Code review

Copilot code review may not open linked files, so the essentials of `roles/reviewer.md` are repeated here. If the two differ, `roles/reviewer.md` wins and this section must be updated.

When reviewing a pull request:

- Compare the code with the specification in `docs/spec/` (class diagram and sequence diagrams in `docs/spec/models/`, test frames in `docs/spec/test/`), not with your own preferences.
- Check that class, method and field names match the class diagram.
- Check the layers: `controllers → services → dao → models`. A controller must never call a DAO.
- Check that every acceptance criterion or test frame in the linked issue has a test whose name contains the test case ID (`test_tc_<uc>_<k>_...` or `'TC_<UC>_<k> ...'`).
- Flag any existing test that was modified, skipped or weakened, any new dependency not listed in the pull request with its reason, any key, password or personal data, any file outside the issue's scope.
- Check that every change in `docs/` (specification, models, `docs/conventions.md`) is listed in the pull request with its reason, and flag any change that only bends the specification to fit the code.
- For each finding give: file, line, what the specification says, what the code does.
- Do not comment on formatting or style: `ruff`, `flutter analyze` and `dart format` already enforce it in CI.
- Write the review in English.
