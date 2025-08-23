# Branch Protection (manual)

Recommended GitHub settings for `main`:
- Require a pull request before merging (1 approval)
- Require status checks to pass: `validate_yaml`, `simulate_on_pr`
- Require conversations resolved
- Require signed commits (optional)
- Block force pushes; block deletions

Org-level admins: Settings → Branches → Add rule → `main`
