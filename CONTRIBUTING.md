# Contributing (Maytapi team)

## Push access

Commits and pushes go out as the **maytapi-com** GitHub account, never a personal one.

1. Create your own key (do not share private keys):
   `ssh-keygen -t ed25519 -C "maytapi-<your-name>" -f ~/.ssh/maytapi_github_ed25519`
2. Add to `~/.ssh/config` (on Windows `C:\Users\<you>\.ssh\config`, IdentityFile with a Windows path):
   ```
   Host github-maytapi
     HostName github.com
     User git
     IdentityFile ~/.ssh/maytapi_github_ed25519
     IdentitiesOnly yes
   ```
3. Add the `.pub` key to the maytapi-com account (Settings → SSH and GPG keys → New SSH key).
4. Clone next to web-template and set the commit identity:
   ```
   git clone git@github-maytapi:maytapi-com/maytapi-python.git
   cd maytapi-python
   git config user.name maytapi-com
   git config user.email maytapi.com@gmail.com
   git config core.hooksPath .githooks   # refuses commits with another email
   ```

## Keeping up with the API (coverage.json)

The API reference lives in web-template (`src/public/documentations/maytapi_doc.json`).
This SDK wraps a chosen subset of it; `coverage.json` records which:

- `endpoints` / `messageTypes`: wrapped, with the SDK method name(s)
- `fields`: body fields the SDK sends (checked against the spec)
- `skip` / `skipTypes`: deliberately not wrapped, with the reason
- `pending` / `pendingTypes`: new in the spec, decision pending

`node scripts/docs-sync` in web-template reports new, removed and changed endpoints for this repo;
`apply` adds new ones to `pending` and writes a method skeleton to `drafts/` (git-ignored).
To wrap one: turn the draft into code with tests, move the key from `pending` to `endpoints`
(or `messageTypes`), update CHANGELOG and bump the version. Not wrapping it: move it to `skip` with a reason.
The coverage test fails if a listed method does not exist.

## Release

Bump the version, merge, then publish a GitHub Release tagged `v<version>`; the publish workflow
uploads to the registry with trusted publishing (no tokens in the repo).
