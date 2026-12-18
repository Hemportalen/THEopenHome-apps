#!/usr/bin/env python3
"""Train THEsmartHome's wake word ("Hej huset") in Google Colab.

The notebook train_wake_word.ipynb runs this with the code Home Assistant
showed. It needs nothing else:

1. Fetches the household's recordings from Home Assistant (with the code's
   one-time ticket).
2. Makes thousands of synthetic examples with Piper: Swedish voices saying
   the phrase, and many English voices saying it as it sounds, plus the words
   that sound alike but are not it.
3. Trains a microWakeWord model (the kind the Satellite1 runs) with the
   household's own voices weighted in, and tests it on recordings of the
   household it has not trained on.
4. Sends <word>.tflite, <word>.json and how good it is back to Home
   Assistant, and says how far it has come along the way.

If something goes wrong, Home Assistant is told, so the panels do not wait.

Based on the microWakeWord training notebook by Kevin Ahrendt (Apache 2.0):
https://github.com/kahrendt/microWakeWord
"""

from __future__ import annotations

import argparse
import base64
import io
import json
import os
import random
import shutil
import subprocess
import sys
import time
import traceback
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

MICROWAKEWORD = "git+https://github.com/kahrendt/microWakeWord@4665173cd35f1cff9a61e06fc427f124766c488e"
AUDIO_METADATA = "git+https://github.com/whatsnowplaying/audio-metadata@d4ebb238e6a401bb1a5aaaac60c9e2b3cb30929f"
PACKAGES = [AUDIO_METADATA, MICROWAKEWORD, "piper-sample-generator", "datasets>=3,<4", "soundfile", "pyyaml"]
GENERATOR = "https://github.com/rhasspy/piper-sample-generator/releases/download/v2.0.0/en_US-libritts_r-medium.pt"
VOICES = "https://huggingface.co/rhasspy/piper-voices/resolve/main/"
SWEDISH_VOICES = ["sv/sv_SE/nst/medium/sv_SE-nst-medium", "sv/sv_SE/lisa/medium/sv_SE-lisa-medium"]
NEGATIVES = "https://huggingface.co/datasets/kahrendt/microwakeword/resolve/main/"
# How an English voice says it so that it sounds Swedish.
SOUNDS_LIKE = {"hej huset": ["hey hoo set", "hey hooset", "hay hoo-set", "hey who set"]}
MAX_FALSE_ACCEPTS = 0.5  # per hour: the cutoff is chosen as the best recall below this
STEPS = 10000
WORK = Path("/content/hej_huset") if Path("/content").exists() else Path("hej_huset_work")

# Share of the whole run each stage takes, for the progress bar on the panels.
STAGES = {"install": 0.05, "recordings": 0.07, "samples": 0.17, "augmentation": 0.30, "features": 0.42, "negatives": 0.50, "train": 0.95, "send": 1.0}
FIRST_GUESS = 60 * 60  # seconds for the whole run, before anything has been measured


class HomeAssistant:
    """The way back to Home Assistant, with the one-time ticket."""

    def __init__(self, code: str) -> None:
        padded = code.strip() + "=" * (-len(code.strip()) % 4)
        try:
            data = json.loads(base64.urlsafe_b64decode(padded))
            self.url, self.ticket, self.word = data["url"].rstrip("/"), data["ticket"], data.get("word", "hej_huset")
        except Exception as err:  # noqa: BLE001
            raise SystemExit("The code is not right. Copy it again from the notification in Home Assistant.") from err
        self.started = time.time()

    def _url(self, step: str) -> str:
        return f"{self.url}/api/thesmarthome/colab/{step}?ticket={self.ticket}"

    def _send(self, step: str, body: bytes, content_type: str, timeout: float = 60) -> bytes:
        request = urllib.request.Request(self._url(step), data=body, method="POST", headers={"Content-Type": content_type})
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.read()

    def package(self) -> bytes:
        try:
            with urllib.request.urlopen(self._url("package"), timeout=300) as response:
                return response.read()
        except urllib.error.HTTPError as err:
            if err.code == 403:
                raise SystemExit("Home Assistant does not accept the code. Press Optimera väckningsordet again for a new one.") from err
            raise

    def progress(self, stage: str) -> None:
        share = STAGES[stage]
        elapsed = time.time() - self.started
        remaining = elapsed / share - elapsed if share > 0.1 else FIRST_GUESS * (1 - share)
        print(f"[{share:4.0%}] {stage}", flush=True)
        try:
            self._send("progress", json.dumps({"progress": share, "remaining": round(remaining)}).encode(), "application/json")
        except Exception as err:  # noqa: BLE001 - the training goes on even if Home Assistant missed one
            print(f"(Could not tell Home Assistant how far it has come: {err})", flush=True)

    def failed(self, error: str) -> None:
        try:
            self._send("failed", json.dumps({"error": error[-300:]}).encode(), "application/json")
        except Exception:  # noqa: BLE001
            pass

    def result(self, body: bytes) -> dict:
        return json.loads(self._send("result", body, "application/zip", timeout=300) or b"{}")


def run(*args: str, cwd: Path | None = None) -> None:
    print("$", " ".join(args), flush=True)
    subprocess.run(args, check=True, cwd=cwd)


def download(url: str, target: Path) -> Path:
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        urllib.request.urlretrieve(url, target)
    return target


# ------------------------------------------------------------------ the stages


def install() -> None:
    run(sys.executable, "-m", "pip", "install", "-q", *PACKAGES)


def recordings(ha: HomeAssistant) -> dict:
    folder = WORK / "recordings"
    shutil.rmtree(folder, ignore_errors=True)
    with zipfile.ZipFile(io.BytesIO(ha.package())) as zipped:
        zipped.extractall(folder)
    info = json.loads((folder / "info.json").read_text(encoding="utf-8"))
    positives = sorted((folder / "personal_samples").glob("*.wav"))
    negatives = sorted((folder / "negative_samples").glob("*.wav"))
    if len(positives) < 5:
        raise SystemExit(f"Only {len(positives)} recordings of the wake word. Record more with Lär känna on a panel first.")
    print(f"{len(positives)} recordings of the wake word and {len(negatives)} of words that are not it", flush=True)
    # Keep a few of each person's recordings aside to test the model on voices it has not trained on.
    random.seed(10)
    test = set(random.sample(positives, max(2, len(positives) // 5)))
    for name, files in (("real_train", [p for p in positives if p not in test]), ("real_test", sorted(test)), ("real_negative", negatives)):
        target = WORK / name
        shutil.rmtree(target, ignore_errors=True)
        target.mkdir(parents=True)
        for path in files:
            shutil.copy2(path, target / path.name)
    return info


def generate(text: str, models: list[str], count: int, out: Path, batch: int = 1, speakers: int | None = None) -> None:
    out.mkdir(parents=True, exist_ok=True)
    args = [sys.executable, "-m", "piper_sample_generator", text, "--max-samples", str(count), "--output-dir", str(out), "--batch-size", str(batch)]
    for model in models:
        args += ["--model", model]
    if speakers:
        args += ["--max-speakers", str(speakers)]
    run(*args)


def samples(info: dict) -> None:
    models = WORK / "models"
    generator = str(download(GENERATOR, models / "en_US-libritts_r-medium.pt"))
    swedish = []
    for voice in SWEDISH_VOICES:
        try:
            onnx = download(VOICES + voice + ".onnx", models / (Path(voice).name + ".onnx"))
            download(VOICES + voice + ".onnx.json", models / (Path(voice).name + ".onnx.json"))
            swedish.append(str(onnx))
        except Exception as err:  # noqa: BLE001 - one voice less is fine
            print(f"(Voice {voice} not available: {err})", flush=True)
    phrase = info["phrase"]
    positive, negative = WORK / "generated", WORK / "generated_negative"
    for folder in (positive, negative):
        shutil.rmtree(folder, ignore_errors=True)
    n = 0
    if swedish:
        generate(phrase, swedish, 1500, WORK / "tmp" / f"p{n}")
        n += 1
    for sounds in SOUNDS_LIKE.get(phrase, [phrase]):
        generate(sounds, [generator], 1000, WORK / "tmp" / f"p{n}", batch=50, speakers=600)
        n += 1
    for k, word in enumerate(info.get("reject") or []):
        if swedish:
            generate(word, swedish, 150, WORK / "tmp" / f"n{k}s")
        generate(word, [generator], 150, WORK / "tmp" / f"n{k}e", batch=50, speakers=600)
    # One folder per kind, with names that do not collide.
    for source in sorted((WORK / "tmp").iterdir()):
        target = positive if source.name.startswith("p") else negative
        target.mkdir(parents=True, exist_ok=True)
        for wav in source.glob("*.wav"):
            wav.replace(target / f"{source.name}_{wav.name}")
    shutil.rmtree(WORK / "tmp", ignore_errors=True)


def augmentation_data() -> None:
    """Rooms, noise and music to mix in. From the microWakeWord notebook (non-commercial use)."""
    import datasets  # noqa: PLC0415 - installed above
    import numpy as np  # noqa: PLC0415
    import scipy.io.wavfile  # noqa: PLC0415

    os.chdir(WORK)
    rirs = WORK / "mit_rirs"
    if not rirs.exists():
        rirs.mkdir()
        for row in datasets.load_dataset("davidscripka/MIT_environmental_impulse_responses", split="train", streaming=True):
            name = row["audio"]["path"].split("/")[-1]
            scipy.io.wavfile.write(rirs / name, 16000, (row["audio"]["array"] * 32767).astype(np.int16))
    for name, url, archive, pattern in (
        ("audioset", "https://huggingface.co/datasets/agkphysics/AudioSet/resolve/main/data/bal_train09.tar", "bal_train09.tar", "**/*.flac"),
        ("fma", "https://huggingface.co/datasets/mchl914/fma_xsmall/resolve/main/fma_xs.zip", "fma_xs.zip", "**/*.mp3"),
    ):
        out = WORK / f"{name}_16k"
        if out.exists():
            continue
        raw = WORK / name
        raw.mkdir(exist_ok=True)
        download(url, raw / archive)
        if archive.endswith(".tar"):
            run("tar", "-xf", archive, cwd=raw)
        else:
            run("unzip", "-q", "-o", archive, cwd=raw)
        out.mkdir()
        clips = datasets.Dataset.from_dict({"audio": [str(p) for p in raw.glob(pattern)]}).cast_column("audio", datasets.Audio(sampling_rate=16000))
        for row in clips:
            target = out / (Path(row["audio"]["path"]).stem + ".wav")
            scipy.io.wavfile.write(target, 16000, (row["audio"]["array"] * 32767).astype(np.int16))


def features() -> None:
    """Spectrograms of every example, mixed with rooms and noise, as microWakeWord reads them."""
    from microwakeword.audio.augmentation import Augmentation  # noqa: PLC0415
    from microwakeword.audio.clips import Clips  # noqa: PLC0415
    from microwakeword.audio.spectrograms import SpectrogramGeneration  # noqa: PLC0415
    from mmap_ninja.ragged import RaggedMmap  # noqa: PLC0415

    augmenter = Augmentation(
        augmentation_duration_s=3.2,
        augmentation_probabilities={
            "SevenBandParametricEQ": 0.1,
            "TanhDistortion": 0.1,
            "PitchShift": 0.1,
            "BandStopFilter": 0.1,
            "AddColorNoise": 0.1,
            "AddBackgroundNoise": 0.75,
            "Gain": 1.0,
            "RIR": 0.5,
        },
        impulse_paths=[str(WORK / "mit_rirs")],
        background_paths=[str(WORK / "fma_16k"), str(WORK / "audioset_16k")],
        background_min_snr_db=-5,
        background_max_snr_db=10,
        min_jitter_s=0.195,
        max_jitter_s=0.205,
    )

    def build(source: str, target: str, splits: dict[str, tuple[str | None, int, int]], real: bool = False) -> None:
        clips = Clips(
            input_directory=str(WORK / source),
            file_pattern="*.wav",
            max_clip_duration_s=None,
            # The household's recordings are whole answers from a Satellite1: cut away the silence around the words.
            remove_silence=real,
            trimmed_clip_duration_s=2.5 if real else None,
            random_split_seed=None if real else 10,
            split_count=0.1,
        )
        for folder, (split, repeat, slide) in splits.items():
            out = WORK / "features" / target / folder
            if out.exists():
                continue
            out.mkdir(parents=True)
            generation = SpectrogramGeneration(clips=clips, augmenter=augmenter, slide_frames=slide, step_ms=10)
            RaggedMmap.from_generator(
                out_dir=str(out / f"{target}_mmap"),
                sample_generator=generation.spectrogram_generator(split=split, repeat=repeat),
                batch_size=100,
                verbose=True,
            )

    standard = {"training": ("train", 2, 10), "validation": ("validation", 1, 10), "testing": ("test", 1, 1)}
    build("generated", "generated", standard)
    build("generated_negative", "generated_negative", {"training": ("train", 2, 10), "validation": ("validation", 1, 10)})
    # The household's own voices: few recordings, so each is mixed with many rooms and noises.
    build("real_train", "real", {"training": (None, 40, 10)}, real=True)
    build("real_negative", "real_negative", {"training": (None, 20, 10)}, real=True)
    # Also tested on recordings of the household the model has not trained on.
    build("real_test", "real_test", {"testing": (None, 1, 1)}, real=True)


def negatives() -> None:
    """Ready-made spectrograms of speech, parties and silence, from the microWakeWord project."""
    out = WORK / "negative_datasets"
    out.mkdir(exist_ok=True)
    for name in ("dinner_party", "dinner_party_eval", "no_speech", "speech"):
        if (out / name).exists():
            continue
        archive = download(NEGATIVES + f"{name}.zip", out / f"{name}.zip")
        run("unzip", "-q", "-o", str(archive), "-d", str(out))
        archive.unlink()


def train() -> Path:
    import yaml  # noqa: PLC0415

    def features_set(folder: str, sampling: float, penalty: float, truth: bool, truncation: str) -> dict:
        return {"features_dir": str(folder), "sampling_weight": sampling, "penalty_weight": penalty, "truth": truth, "truncation_strategy": truncation, "type": "mmap"}

    f = WORK / "features"
    n = WORK / "negative_datasets"
    config = {
        "window_step_ms": 10,
        "train_dir": str(WORK / "trained"),
        "features": [
            features_set(f / "generated", 2.0, 1.0, True, "truncate_start"),
            features_set(f / "real", 3.0, 1.0, True, "truncate_start"),
            features_set(f / "real_test", 0.0, 1.0, True, "truncate_start"),
            features_set(f / "generated_negative", 3.0, 2.0, False, "truncate_start"),
            features_set(f / "real_negative", 3.0, 2.0, False, "truncate_start"),
            features_set(n / "speech", 10.0, 1.0, False, "random"),
            features_set(n / "dinner_party", 10.0, 1.0, False, "random"),
            features_set(n / "no_speech", 5.0, 1.0, False, "random"),
            features_set(n / "dinner_party_eval", 0.0, 1.0, False, "split"),
        ],
        "training_steps": [STEPS],
        "positive_class_weight": [1],
        "negative_class_weight": [20],
        "learning_rates": [0.001],
        "batch_size": 128,
        "time_mask_max_size": [0],
        "time_mask_count": [0],
        "freq_mask_max_size": [0],
        "freq_mask_count": [0],
        "eval_step_interval": 500,
        "clip_duration_ms": 1800,  # two words
        "target_minimization": 0.9,
        "minimization_metric": None,
        "maximization_metric": "average_viable_recall",
    }
    (WORK / "training_parameters.yaml").write_text(yaml.dump(config))
    run(
        sys.executable, "-m", "microwakeword.model_train_eval",
        "--training_config", str(WORK / "training_parameters.yaml"),
        "--train", "1",
        "--restore_checkpoint", "1",
        "--test_tf_nonstreaming", "0",
        "--test_tflite_nonstreaming", "0",
        "--test_tflite_nonstreaming_quantized", "0",
        "--test_tflite_streaming", "0",
        "--test_tflite_streaming_quantized", "1",
        "--use_weights", "best_weights",
        "mixednet",
        "--pointwise_filters", "64,64,64,64",
        "--repeat_in_block", "1, 1, 1, 1",
        "--mixconv_kernel_sizes", "[5], [7,11], [9,15], [23]",
        "--residual_connection", "0,0,0,0",
        "--first_conv_filters", "32",
        "--first_conv_kernel_size", "5",
        "--stride", "3",
        cwd=WORK,
    )
    return WORK / "trained" / "tflite_stream_state_internal_quant"


def choose_cutoff(roc: str) -> dict:
    """The best recall with at most MAX_FALSE_ACCEPTS false wake-ups an hour, from microWakeWord's test."""
    points = []
    for line in roc.splitlines():
        # "Cutoff 0.95: frr=0.0312; faph=0.250"
        if line.startswith("Cutoff "):
            try:
                cutoff = float(line.split()[1].rstrip(":"))
                frr = float(line.split("frr=")[1].split(";")[0])
                faph = float(line.split("faph=")[1])
            except (IndexError, ValueError):
                continue
            points.append((cutoff, frr, faph))
    if not points:
        return {}
    allowed = [p for p in points if p[2] <= MAX_FALSE_ACCEPTS] or [min(points, key=lambda p: p[2])]
    cutoff, frr, faph = min(allowed, key=lambda p: (p[1], -p[0]))
    return {"probability_cutoff": round(min(0.99, max(0.5, cutoff)), 2), "recall": round(1 - frr, 4), "false_accepts_per_hour": round(faph, 3)}


def package(folder: Path, info: dict) -> tuple[bytes, dict]:
    word = info["word"]
    model = folder / "stream_state_internal_quant.tflite"
    if not model.exists():
        raise RuntimeError("The training made no model")
    roc = folder / "tflite_streaming_roc.txt"
    chosen = choose_cutoff(roc.read_text() if roc.exists() else "")
    manifest = {
        "type": "micro",
        "wake_word": info["phrase"],
        "author": "THEsmartHome (THEaiBrain, Google Colab)",
        "website": "https://github.com/Hemportalen/THEsmartHome-apps",
        "model": f"{word}.tflite",
        "trained_languages": ["sv"],
        "version": 2,
        "micro": {
            "probability_cutoff": chosen.get("probability_cutoff", 0.9),
            "sliding_window_size": 5,
            "feature_step_size": 10,
            "tensor_arena_size": 30000,
            "minimum_esphome_version": "2024.7.0",
        },
    }
    result = {k: chosen[k] for k in ("recall", "false_accepts_per_hour") if k in chosen}
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zipped:
        zipped.write(model, f"{word}.tflite")
        zipped.writestr(f"{word}.json", json.dumps(manifest, indent=2, ensure_ascii=False))
        zipped.writestr("result.json", json.dumps(result))
    return buffer.getvalue(), result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--code", required=True, help="the code from the notification in Home Assistant")
    args = parser.parse_args()
    ha = HomeAssistant(args.code)
    WORK.mkdir(parents=True, exist_ok=True)
    try:
        install()
        ha.progress("install")
        info = recordings(ha)
        ha.progress("recordings")
        samples(info)
        ha.progress("samples")
        augmentation_data()
        ha.progress("augmentation")
        features()
        ha.progress("features")
        negatives()
        ha.progress("negatives")
        folder = train()
        ha.progress("train")
        body, result = package(folder, info)
        answer = ha.result(body)
    except SystemExit as err:
        ha.failed(str(err))
        raise
    except BaseException as err:
        ha.failed(f"{type(err).__name__}: {err}")
        traceback.print_exc()
        raise SystemExit(f"The training stopped: {err}") from err
    print(flush=True)
    print("Klart! / Done!", flush=True)
    print(f"Recall on the test recordings: {result.get('recall', '?')}, false wake-ups per hour: {result.get('false_accepts_per_hour', '?')}")
    if answer.get("improved"):
        print(f"Home Assistant took the new version into use (version {answer.get('version')}).")
    else:
        print("The new version was not better than the one in use, so Home Assistant kept the old one.")


if __name__ == "__main__":
    main()
