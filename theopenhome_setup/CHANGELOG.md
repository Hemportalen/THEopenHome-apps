# Changelog

## 0.4.0

- All THEopenHome packages: core (house mode, notifications, defaults), presence, lighting, climate, energy, security, outdoor, household, panels and assistant, next to Follow me.
- Wall panel login (trusted_networks) now lives in configuration.yaml, since Home Assistant does not read it from a package. New installations get it; if you already have a configuration.yaml, the notification and the documentation show what to add.
- Packages find devices through areas, device classes and labels. See packages/theopenhome/README.md for the labels.

## 0.3.0

- Follow me: music follows to several rooms in sync when people leave in different directions. A room that empties turns off (right away when the music moved on, otherwise after 2 minutes). Other people's music is never touched.

## 0.2.0

- Follow me (Följ efter mig): music follows presence to the next room. No one is tracked, and music in other rooms is never touched.

## 0.1.0

- First version: folder structure, packages and themes loading, secrets, configuration check and notification.
