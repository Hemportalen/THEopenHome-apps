# THEopenHome packages

One folder per function. `configuration.yaml` loads everything under `packages/` with `!include_dir_named packages`, including subfolders.

All THEopenHome packages live in this `theopenhome/` folder, so they never collide with your own packages next to it. Each file is prefixed `theopenhome_`, for example `lighting/theopenhome_lighting.yaml`, because Home Assistant names each package after its file name.

The [THEopenHome Setup app](../../../README.md#install) keeps this folder up to date. Do not edit files here; put your own changes in a package outside `theopenhome/`.

| Package | Contents |
|---|---|
| [core](core/) | HTTP, trusted networks for the panels, recorder, logger |
| [presence](presence/) | mmWave presence per room (someone is there, never who) |
| [lighting](lighting/) | Scenes and evening mode per room |
| [climate](climate/) | Floor heating, ventilation |
| [energy](energy/) | Electricity price and forecast, solar, battery, grid |
| [security](security/) | Alarm (Alarmo), locks, gate, cameras, licence plate recognition |
| [outdoor](outdoor/) | Weather station, pool, garden and terrace lighting |
| [household](household/) | Robot vacuum, lawn mower |
| [media](media/) | Room speakers, Music Assistant, "Follow me" |
| [panels](panels/) | Helpers and settings for the wall panels |
| [assistant](assistant/) | Local AI, Assist pipeline, voice |

## Rules

- Refer to secrets with `!secret`, never with real values.
- Use entity IDs that describe the function, not the house (`light.kitchen_ceiling`, not a person's name).
- No approved licence plates, codes or names in YAML. They live in Home Assistant's storage.
