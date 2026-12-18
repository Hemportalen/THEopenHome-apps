# THEsmartHome apps

Home Assistant apps for [THEsmartHome](https://github.com/Hemportalen/THEsmartHome) (formerly THEopenHome).

[![Add repository](https://my.home-assistant.io/badges/supervisor_add_addon_repository.svg)](https://my.home-assistant.io/redirect/supervisor_add_addon_repository/?repository_url=https%3A%2F%2Fgithub.com%2FHemportalen%2FTHEsmartHome-apps)

Or add it by hand: **Settings → Apps → App store → ⋮ → Repositories**, and paste `https://github.com/Hemportalen/THEsmartHome-apps`.

## Apps

| App | Description |
|---|---|
| [THEaiBrain](theaibrain/) | THEsmartHome's AI brain for a house without a computer for AI. It learns the household's habits and suggests what the house could do; your cloud AI in Home Assistant (such as ChatGPT) writes the suggestions, so the heavy work is done in the cloud. |
| [THEopenHome Setup](theopenhome_setup/) | Adds the THEopenHome folder structure and packages to your configuration without touching your own files. |

## For maintainers

The files the setup app installs are a copy of [`Home Assistant/config`](https://github.com/Hemportalen/THEopenHome/tree/main/Home%20Assistant/config) in the main repository. To update them:

```bash
scripts/sync-payload.sh /path/to/THEopenHome
```

Then raise `version` in `theopenhome_setup/config.yaml` and add a line to `CHANGELOG.md`. Users get the update as a normal app update.

### THEaiBrain

The brain's code is in [`THEaiBrain`](https://github.com/Hemportalen/THEsmartHome/tree/main/THEaiBrain) in the main repository. The main repository is private, so the app carries a copy in `theaibrain/brain`. After a change to the brain:

```bash
scripts/sync-brain.sh /path/to/THEsmartHome
```

Then raise `version` in `theaibrain/config.yaml` to the brain's version and add a line to `theaibrain/CHANGELOG.md`.

## License

[MIT](LICENSE)
