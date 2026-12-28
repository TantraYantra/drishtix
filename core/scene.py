"""Local scene tagging: which kinds of things a photo shows.

The model is MobileNetV2 from the ONNX Model Zoo (Apache-2.0), trained on ImageNet.
It runs on the CPU and works offline once its file is present. The file is
downloaded once from a pinned GitHub URL and must match a pinned SHA-256; nothing
else is contacted. Its 1,000 ImageNet classes are grouped into a small set of
everyday categories. Only a group whose combined probability is high enough
becomes a tag, so an unclear photo gets no tag rather than a guess.
"""
from __future__ import annotations

import logging
from pathlib import Path

import numpy as np
from PIL import Image

from app_paths import MODELS_DIR

logger = logging.getLogger(__name__)

MODEL_ID = "mobilenetv2-7"
MODEL_FILE = "mobilenetv2-7.onnx"
MODEL_URL = (
    "https://github.com/onnx/models/raw/main/validated/vision/classification/"
    "mobilenet/model/mobilenetv2-7.onnx"
)
MODEL_SHA256 = "c1c513582d56afceff8516c73804e484c81c6a830712ab6d682253f4a3cd042f"
MODEL_SIZE_BYTES = 14_246_826

# Release gate. The ImageNet training-data terms are limited to non-commercial
# research, and whether they reach trained weights is unresolved (see NOTICE). Until
# that is settled, the public release does not download or run this model. Developers
# and source-run tests enable it with DRISHTIX_DEV_MODELS=1. The production
# executable ignores that variable (core/dev_gate.py).
MODEL_RELEASE_APPROVED = False


def tagging_allowed(settings: dict) -> bool:
    """True when smart categories may run: the user has them on, and the model is released or in development."""
    from core.dev_gate import developer_models_enabled

    if not settings.get("smart_categories", True):
        return False
    return MODEL_RELEASE_APPROVED or developer_models_enabled()


INPUT_SIZE = 224
RESIZE_SHORT_SIDE = 256
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)

# A tag is kept only when the group's summed probability reaches this value.
MIN_TAG_SCORE = 0.20

# ImageNet class indices (0-based, as in core/scene_labels.txt). Verified by
# tests/test_scene.py against the label names.
_PETS = frozenset(range(151, 269)) | frozenset(range(281, 286))  # dog breeds, domestic cats
_ANIMALS = frozenset(range(0, 398)) - _PETS
_FOOD = frozenset(range(924, 968)) | {969}  # guacamole .. espresso, eggnog (not "cup")
_LANDSCAPE = frozenset(range(970, 981)) - {971}  # alp .. volcano (not "bubble")
_PEOPLE = frozenset({981, 982, 983})  # ballplayer, groom, scuba diver

# Named classes, matched on the first name in the label (before the first comma).
_VEHICLE_NAMES = frozenset({
    "airliner", "ambulance", "bicycle-built-for-two", "cab", "convertible", "fire engine",
    "fireboat", "freight car", "garbage truck", "go-kart", "golfcart", "jeep", "limousine",
    "liner", "minivan", "Model T", "moped", "motor scooter", "mountain bike", "passenger car",
    "pickup", "police van", "racer", "school bus", "snowplow", "space shuttle", "speedboat",
    "sports car", "streetcar", "tow truck", "tractor", "trailer truck", "tricycle",
    "trolleybus", "warplane",
})
_BUILDING_NAMES = frozenset({
    "barn", "bell cote", "boathouse", "castle", "church", "dome", "greenhouse", "library",
    "monastery", "mosque", "obelisk", "palace", "planetarium", "prison", "steel arch bridge",
    "stupa", "suspension bridge", "triumphal arch", "viaduct",
})
_DOCUMENT_NAMES = frozenset({
    "book jacket", "comic book", "crossword puzzle", "desktop computer", "laptop", "menu",
    "monitor", "notebook", "screen", "web site",
})

# Group name shown to the user and stored as the tag.
CATEGORY_GROUPS: tuple[tuple[str, str], ...] = (
    ("Pets", "pets"),
    ("Animals", "animals"),
    ("Food & drink", "food"),
    ("Landscapes", "landscapes"),
    ("Vehicles", "vehicles"),
    ("Buildings", "buildings"),
    ("Documents & screens", "documents"),
    ("People", "people"),
)


def _label_names() -> list[str]:
    path = Path(__file__).with_name("scene_labels.txt")
    names: list[str] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        _wnid, _, description = line.strip().partition(" ")
        names.append(description.split(",", 1)[0].strip())
    if len(names) != 1000:
        raise RuntimeError(f"scene_labels.txt must hold 1000 labels, found {len(names)}")
    return names


def group_members() -> dict[str, frozenset[int]]:
    """Class indices belonging to each tag group."""
    names = _label_names()
    by_name = {name: index for index, name in enumerate(names)}
    named = lambda wanted: frozenset(by_name[n] for n in wanted if n in by_name)  # noqa: E731
    return {
        "Pets": _PETS,
        "Animals": _ANIMALS,
        "Food & drink": _FOOD,
        "Landscapes": _LANDSCAPE,
        "Vehicles": named(_VEHICLE_NAMES),
        "Buildings": named(_BUILDING_NAMES),
        "Documents & screens": named(_DOCUMENT_NAMES),
        "People": _PEOPLE,
    }


def preprocess(image: Image.Image) -> np.ndarray:
    """Resize, centre-crop and normalise one photo as the model expects (NCHW float32)."""
    rgb = image.convert("RGB")
    width, height = rgb.size
    # A box reduction by an integer factor first keeps a 12 MP frame cheap to resize.
    factor = min(width, height) // RESIZE_SHORT_SIDE
    if factor > 1:
        rgb = rgb.reduce(factor)
        width, height = rgb.size
    scale = RESIZE_SHORT_SIDE / min(width, height)
    rgb = rgb.resize(
        (max(RESIZE_SHORT_SIDE, round(width * scale)), max(RESIZE_SHORT_SIDE, round(height * scale))),
        Image.Resampling.BILINEAR,
    )
    width, height = rgb.size
    left = (width - INPUT_SIZE) // 2
    top = (height - INPUT_SIZE) // 2
    rgb = rgb.crop((left, top, left + INPUT_SIZE, top + INPUT_SIZE))
    pixels = np.asarray(rgb, dtype=np.float32) / 255.0
    pixels = (pixels - MEAN) / STD
    return pixels.transpose(2, 0, 1)[np.newaxis].astype(np.float32)


def softmax(logits: np.ndarray) -> np.ndarray:
    shifted = logits - np.max(logits)
    exp = np.exp(shifted)
    return exp / np.sum(exp)


def tags_from_logits(logits: np.ndarray, members: dict[str, frozenset[int]] | None = None) -> dict[str, float]:
    """Turn raw class scores into tag -> probability for every group that is confident.

    A group's score is the sum of its classes' probabilities. Large groups (for
    example about 275 animal classes) collect probability even when the model is
    unsure, so a group must also beat its share of a uniform output: three times
    the fraction of all classes it contains. Otherwise an unclear photo would be
    tagged "Animals" by size alone.
    """
    probabilities = softmax(np.asarray(logits, dtype=np.float64).reshape(-1))
    members = members or group_members()
    total_classes = probabilities.size
    tags: dict[str, float] = {}
    for group, indices in members.items():
        if not indices:
            continue
        score = float(sum(probabilities[index] for index in indices))
        baseline = 3.0 * len(indices) / total_classes
        if score >= max(MIN_TAG_SCORE, baseline):
            tags[group] = round(score, 4)
    return tags


def ensure_model() -> Path:
    """Return the verified model file, downloading it once from the pinned URL."""
    from uniface.model_store import download_file, verify_file_hash

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    destination = MODELS_DIR / MODEL_FILE
    if destination.exists():
        if verify_file_hash(str(destination), MODEL_SHA256):
            return destination
        logger.warning("Scene model failed its hash check; downloading it again")
        destination.unlink()
    try:
        download_file(MODEL_URL, str(destination), expected_hash=MODEL_SHA256, timeout=60, max_retries=3)
    except ConnectionError as exc:
        raise RuntimeError(
            "The smart-category model is missing and could not be downloaded from GitHub. "
            "Check your internet connection and scan again. Details: " + str(exc)
        ) from exc
    return destination


class SceneTagger:
    """Loads the model on first use and tags one photo at a time on the CPU."""

    def __init__(self) -> None:
        self._session = None
        self._input_name = ""
        self._members = group_members()
        self.unavailable_reason: str | None = None

    def _load(self) -> None:
        if self._session is not None:
            return
        import onnxruntime as ort

        path = ensure_model()
        # Two threads keep the classifier cheap and leave the window responsive during a scan.
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self._session = ort.InferenceSession(str(path), options, providers=["CPUExecutionProvider"])
        self._input_name = self._session.get_inputs()[0].name

    def tags_for(self, image: Image.Image) -> dict[str, float]:
        """Tags for one photo. Raises RuntimeError if the model cannot be loaded."""
        if self.unavailable_reason:
            raise RuntimeError(self.unavailable_reason)
        try:
            self._load()
        except RuntimeError as exc:
            self.unavailable_reason = str(exc)
            raise
        except Exception as exc:  # corrupt runtime or model file
            self.unavailable_reason = f"The smart-category model could not be loaded: {exc}"
            raise RuntimeError(self.unavailable_reason) from exc
        logits = self._session.run(None, {self._input_name: preprocess(image)})[0]
        return tags_from_logits(logits, self._members)
