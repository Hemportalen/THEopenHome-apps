# Changelog

## 0.6.2

- The habits are kept when the brain or Home Assistant restarts, new devices reach the brain within seconds instead of within an hour, and the brain looks for suggestions again at once when the house changes.

## 0.6.1

- The brain can also leave the writing of a suggestion to THEsmartHome, which asks the AI task chosen under Configure › Assistant. The brain still decides and checks what may be suggested. Voices and the wake word are unchanged.

## 0.6.0

- The wake word can be trained in Google Colab, for free on Google's graphics cards. Optimera väckningsordet shows a notification in Home Assistant with a link and a code; press Run all in Colab and the new version comes back by itself. It is used only if it is better. Needs Home Assistant Cloud or an external URL.
- The app's log shows the brain's address and token, to enter them by hand if THEsmartHome did not find the brain by itself.

## 0.5.0

- First version of THEaiBrain as an app. The brain keeps the history, finds the habits and decides when to suggest something; the suggestion is written by the cloud AI chosen in Home Assistant (AI task), or by Ollama on another computer. Voice recognition runs in the app. THEsmartHome finds the brain by itself.
