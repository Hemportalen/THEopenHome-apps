# THEaiBrain

THEaiBrain is THEsmartHome's AI brain. It learns how the household lives, suggests what the house could do and recognises who is speaking.

This app is for a house **without a computer for AI**. The brain's own work is light and runs here, on Home Assistant. Writing each suggestion is the heavy part, and that is done by the cloud AI you already use in Home Assistant, such as ChatGPT, through Home Assistant's AI task. The app tells it what has happened in the house and what it may suggest; the cloud does the GPU work.

With a Mac or a Windows PC that can run a language model, install THEaiBrain on that computer instead. See [THEaiBrain](https://github.com/Hemportalen/THEsmartHome/tree/main/THEaiBrain).

## Before you start

1. Install THEsmartHome (the integration, through HACS).
2. Set up a cloud AI in Home Assistant, for example **OpenAI**, **Google Generative AI** or **Anthropic**.
3. Choose it as the AI task: **Settings → System → General → AI suggestions**.

## Install

1. Install **THEaiBrain** and press **Start**. The first start takes a few minutes.
2. Home Assistant says that THEsmartHome found THEaiBrain. Accept it under **Settings → Devices & services**.

That is all. Suggestions start after a few days, when the brain has learnt the house's habits.

## Settings

| Setting | What it does |
|---|---|
| AI task | The AI task entity to use. Empty: the one chosen in Home Assistant. |
| Recognise who is speaking | The voice model runs in the app, on the processor, and is downloaded the first time (about 80 MB). Turn it off on a slow machine such as a Raspberry Pi 4. |
| Ollama | Use Ollama on another computer instead of the cloud AI. Then nothing leaves the house. |

## What the cloud AI gets

The names of the rooms and the devices it may suggest something for, the habits in words ("the kitchen light is usually off by 22:50 on weekdays"), what is out of the ordinary right now and the answers to earlier suggestions. It never gets audio, voice profiles or the history itself.

## What the app does not do

Training the wake word needs a graphics card. The ready-made *Hej huset* is used, or it can be trained by THEaiBrain on a computer of your own.
