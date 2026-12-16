# THEopenHome Setup

Adds the THEopenHome structure to your Home Assistant configuration. Press **Start**; the app runs once and stops.

## What it does

1. **Adds what is missing.** Folders and files from THEopenHome are added to `/config`. Your own files are never overwritten.
2. **Keeps THEopenHome's own files up to date.** Everything in a `theopenhome` folder (for example `packages/theopenhome/`) or named `theopenhome_*` belongs to THEopenHome and is updated when you run the app again. Put your own changes outside these folders.
3. **Loads the packages and themes.** If `configuration.yaml` does not already load `packages/` and `themes/`, the app adds the two lines. It saves a backup first (`configuration.yaml.theopenhome-backup-<date>`).
4. **Adds missing secrets.** Values that THEopenHome needs are added to `secrets.yaml` with example values. The notification tells you which ones to fill in.
5. **Checks the configuration.** If the check fails, `configuration.yaml` is restored from the backup.
6. **Tells you what happened** in a notification in Home Assistant.

Then restart Home Assistant.

## Wall panel login

The wall panels log in without a password, but only from their own network. Home Assistant reads this only from `configuration.yaml`, never from a package. A new installation gets it automatically. If you already had a `configuration.yaml`, the app does not change your login settings; add this under `homeassistant:` yourself:

```yaml
  auth_providers:
    - type: homeassistant
    - type: trusted_networks
      trusted_networks:
        - !secret panel_network
```

Set `panel_network` in `secrets.yaml` to the panels' own network (for example `192.168.50.0/24`). Use a network that only the panels are on: every device on it can log in without a password.

## After an update

Run the app again (press **Start**) to get the latest THEopenHome files.

## Removing it

Uninstalling the app leaves the files in place. To remove THEopenHome, delete the `theopenhome` folders and the `theopenhome_*` files.

## What is never touched

`.storage/`, the database, your own packages, automations, scripts, scenes and dashboards.
