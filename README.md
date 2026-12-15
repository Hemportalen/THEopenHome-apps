# THEopenHome apps

Home Assistant apps for [THEopenHome](https://github.com/Hemportalen/THEopenHome).

[![Add repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FHemportalen%2FTHEopenHome-apps)

Or add it by hand: **Settings → Apps → App store → ⋮ → Repositories**, and paste `https://github.com/Hemportalen/THEopenHome-apps`.

## Apps

| App | Description |
|---|---|
| [THEopenHome Setup](theopenhome_setup/) | Adds the THEopenHome folder structure and packages to your configuration without touching your own files. |

## For maintainers

The files the setup app installs are a copy of [`Home Assistant/config`](https://github.com/Hemportalen/THEopenHome/tree/main/Home%20Assistant/config) in the main repository. To update them:

```bash
scripts/sync-payload.sh /path/to/THEopenHome
```

Then raise `version` in `theopenhome_setup/config.yaml` and add a line to `CHANGELOG.md`. Users get the update as a normal app update.

## License

[MIT](LICENSE)
