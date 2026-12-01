# Private Add-on Sync

Home Assistant's add-on store can't add private GitHub repositories. This
add-on fetches them with a GitHub token and copies each add-on folder into
`/addons`, where it shows up under **Local add-ons**. When a repo changes, it
reloads the store so the new version appears as an update.

It also adds an **Add-on Sync** panel to the sidebar where you can:

- see each repo, which add-ons it installed, and whether GitHub has newer commits
- open a pull request, read its diff, and approve, merge or close it
- tick repos and **Pull selected** to install their latest code right away

## Token

The token needs read access to pull add-ons, and write access to approve,
merge or close pull requests from the panel.

- **Fine-grained token (recommended):** GitHub → Settings → Developer settings →
  Fine-grained tokens. Limit it to the repos you list here, with
  **Contents: Read and write** and **Pull requests: Read and write**
  (read-only for both if you only want to view and pull).
- **Classic token:** the `repo` scope. It can reach every private repo you have.

GitHub never lets you approve a pull request you opened yourself, so the
Approve button is disabled on your own pull requests. You can still merge them.

## Configuration

```yaml
github_token: github_pat_xxx
repositories:
  - repo: your-name/your-private-addons
  - repo: your-name/another-repo
    branch: dev
sync_interval_minutes: 60
```

- `repositories`: `owner/name`, plus an optional `branch` (default branch if
  omitted). Every folder with a `config.yaml` (or `.yml`/`.json`) at the repo
  root or one level down is installed. A root-level add-on is named after the
  repo. Only these repos are reachable from the panel.
- `sync_interval_minutes`: how often to pull automatically. `0` pulls once at
  start; after that use **Pull selected** in the panel.

## Notes

- Add-ons install to `/addons/<folder name>`. A folder that already exists and
  wasn't created by this add-on (for example one you copied by hand) is left
  alone and shown as skipped; delete it once and the next pull takes over.
- **Pull after merge** pulls the repo right after merging, when the pull
  request targets the branch this add-on installs from.
- Uninstalling this add-on leaves the synced add-ons in place.
- Local add-ons build on your Home Assistant host, so the first install and
  each update take a little longer than prebuilt images.
