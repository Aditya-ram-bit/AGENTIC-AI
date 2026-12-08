"""Forensic tools the agents can call (plain Python, no AI).

The LLM agents never "look" at pixels or guess facts: they call these functions, which measure the evidence,
and then reason about the results. Every tool returns JSON text and never raises: a problem comes back as
{"error": "..."} so the agent can explain it instead of the program crashing.

  list_cases()                     cases available to investigate
  get_case_file(case_id)           the claim, where it was posted, the media files
  extract_metadata(case_id)        EXIF / PNG metadata: camera, dates, editing software, AI-generator tags
  error_level_analysis(case_id)    ELA: re-compress a JPEG and find regions with a different compression history
  reverse_image_search(case_id)    perceptual hash (dHash) against a local archive of older images
  analyze_audio_video(case_id)     detector report for audio/video evidence (supplied with the case)
  compute_evidence_score(case_id)  rule-based score + verdict computed from the raw tool outputs (not from the LLM)
"""
from __future__ import annotations

import functools
import io
import json
import re
import shutil
from datetime import date, datetime
from pathlib import Path

import numpy as np
from PIL import ExifTags, Image, ImageChops, UnidentifiedImageError

LAB_DIR = Path(__file__).resolve().parent
CASES_DIR = LAB_DIR / "data" / "cases"
ARCHIVE_DIR = LAB_DIR / "data" / "archive"
ELA_DIR = LAB_DIR / "outputs" / "ela"

CASE_ID_RE = re.compile(r"^(case_\d{3}|custom_[a-z0-9_]{1,40})$")
AI_SIGNS = ("stable diffusion", "midjourney", "dall-e", "dall·e", "firefly", "sdxl", "comfyui", "generative",
            "novelai", "imagen", "flux")
EDITORS = ("photoshop", "gimp", "pixlr", "canva", "snapseed", "picsart", "facetune", "affinity")
PRESSURE_WORDS = ("urgent", "confidential", "don't discuss", "do not discuss", "transfer", "gift card", "right now",
                  "immediately", "secret")
ELA_QUALITY, ELA_GRID, ELA_HOT = 90, 16, 4.0      # re-save quality, grid size, "hot" = 4x the median block


class CaseError(ValueError):
    """Unknown or malformed case id, or a broken case file."""


def _json(obj) -> str:
    """Compact JSON: every character the agents read costs free-tier tokens."""
    return json.dumps(obj, ensure_ascii=False, default=str, separators=(",", ":"))


def _safe(tool):
    """Decorator: any exception becomes {"error": ...} so the agent sees a message, not a crash.
    functools.wraps keeps the real signature, which AutoGen reads to build the tool's JSON schema."""
    @functools.wraps(tool)
    def wrapper(*args, **kwargs):
        try:
            return tool(*args, **kwargs)
        except CaseError as err:
            return _json({"error": str(err)})
        except Exception as err:  # noqa: BLE001 - tools must never crash the group chat
            return _json({"error": f"{tool.__name__} failed: {type(err).__name__}: {err}"})
    return wrapper


# ---------------------------------------------------------------------------- case files
def available_cases() -> list[str]:
    return sorted(p.name for p in CASES_DIR.iterdir() if (p / "case.json").exists()) if CASES_DIR.exists() else []


def load_case(case_id: str) -> dict:
    case_id = (case_id or "").strip().lower()
    if not CASE_ID_RE.match(case_id):
        raise CaseError(f"'{case_id}' is not a valid case id (expected e.g. case_001). "
                        f"Available: {', '.join(available_cases())}.")
    path = CASES_DIR / case_id / "case.json"
    if not path.exists():
        raise CaseError(f"Case '{case_id}' does not exist. Available: {', '.join(available_cases())}.")
    try:
        case = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as err:
        raise CaseError(f"The case file of '{case_id}' is broken: {err}") from None
    case["_folder"] = path.parent
    return case


def _images(case: dict) -> list[tuple[dict, Path]]:
    return [(m, case["_folder"] / m["file"]) for m in case.get("media", []) if m.get("type") == "image"]


def _claimed(case: dict) -> date | None:
    try:
        return date.fromisoformat(case.get("claimed_date", ""))
    except ValueError:
        return None


@_safe
def list_cases() -> str:
    """List the cases the squad can investigate, with their titles."""
    return _json([{"case_id": c, "title": load_case(c).get("title", "")} for c in available_cases()])


@_safe
def get_case_file(case_id: str) -> str:
    """Return the case file: the claim to verify, claimed date and place, who posted it, and the media files."""
    case = load_case(case_id)
    return _json({k: v for k, v in case.items() if not k.startswith("_") and k != "detector_report"})


# ---------------------------------------------------------------------------- 1. metadata
def _metadata(case: dict) -> list[dict]:
    results = []
    claimed = _claimed(case)
    for media, path in _images(case):
        if not path.exists():
            results.append({"file": media["file"], "error": "file is missing"})
            continue
        try:
            img = Image.open(path)
        except UnidentifiedImageError:
            results.append({"file": media["file"], "error": "not a readable image"})
            continue
        exif = img.getexif()
        tags = {ExifTags.TAGS.get(k, str(k)): str(v) for k, v in exif.items() if isinstance(v, (str, int, float))}
        tags.update({ExifTags.TAGS.get(k, str(k)): str(v) for k, v in exif.get_ifd(0x8769).items()
                     if isinstance(v, (str, int, float))})
        text_chunks = {k: str(v)[:300] for k, v in img.info.items() if isinstance(v, str)}
        flags = []
        software = (tags.get("Software", "") + " " + " ".join(text_chunks.values())).lower()
        if any(sign in software for sign in AI_SIGNS) or "parameters" in text_chunks:
            flags.append("AI_GENERATOR_SIGNATURE: generation settings or an AI tool name are stored in the file")
        if any(e in software for e in EDITORS):
            flags.append(f"EDITING_SOFTWARE: saved by '{tags.get('Software')}'")
        if not tags.get("Make") and not tags.get("Model"):
            flags.append("NO_CAMERA_METADATA: no camera make/model (stripped, screenshot or generated)")
        taken = tags.get("DateTimeOriginal") or tags.get("DateTime")
        if taken and claimed:
            try:
                taken_date = datetime.strptime(taken[:10], "%Y:%m:%d").date()
                gap = (claimed - taken_date).days
                if gap > 365:
                    flags.append(f"OLD_CAPTURE_DATE: taken {taken_date}, {gap // 365} years before the claimed date "
                                 f"{claimed}")
            except ValueError:
                flags.append(f"UNREADABLE_DATE: {taken}")
        if tags.get("DateTime") and tags.get("DateTimeOriginal") and tags["DateTime"] != tags["DateTimeOriginal"]:
            flags.append(f"MODIFIED_AFTER_CAPTURE: last saved {tags['DateTime']}, captured {tags['DateTimeOriginal']}")
        results.append({
            "file": media["file"], "format": img.format, "size": f"{img.width}x{img.height}",
            "camera": " ".join(filter(None, [tags.get("Make"), tags.get("Model")])) or None,
            "captured": tags.get("DateTimeOriginal"), "last_saved": tags.get("DateTime"),
            "software": tags.get("Software") or text_chunks.get("Software"),
            "embedded_text": text_chunks or None, "flags": flags,
        })
    return results


@_safe
def extract_metadata(case_id: str) -> str:
    """Read EXIF / PNG metadata of every image in the case: camera, capture date, editing software and
    AI-generator signatures, with red flags compared to the claimed date."""
    case = load_case(case_id)
    if not _images(case):
        return _json({"case_id": case["case_id"], "note": "this case has no image files; use analyze_audio_video"})
    return _json({"case_id": case["case_id"], "images": _metadata(case),
                  "limits": "Metadata is easy to remove or fake, so it supports but never proves a conclusion."})


# ---------------------------------------------------------------------------- 2. error level analysis
REGIONS = [["upper-left", "upper-middle", "upper-right"], ["middle-left", "centre", "middle-right"],
           ["lower-left", "lower-middle", "lower-right"]]


def _ela(path: Path, case_id: str) -> dict:
    img = Image.open(path).convert("RGB")
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=ELA_QUALITY)
    diff = np.asarray(ImageChops.difference(img, Image.open(io.BytesIO(buf.getvalue())).convert("RGB")),
                      dtype=float).mean(axis=2)
    h, w = diff.shape
    bh, bw = h // ELA_GRID, w // ELA_GRID
    blocks = np.array([[diff[r * bh:(r + 1) * bh, c * bw:(c + 1) * bw].mean() for c in range(ELA_GRID)]
                       for r in range(ELA_GRID)])
    base = float(np.median(blocks)) + 0.05
    hot = np.argwhere(blocks >= ELA_HOT * base)
    result = {"file": path.name, "mean_error": round(float(diff.mean()), 3),
              "max_block_vs_median": round(float(blocks.max() / base), 1),
              "hot_blocks": int(len(hot)), "hot_share_percent": round(100 * len(hot) / blocks.size, 1)}
    if len(hot):
        rows, cols = hot[:, 0], hot[:, 1]
        box = [int(cols.min() * bw), int(rows.min() * bh), int((cols.max() + 1) * bw), int((rows.max() + 1) * bh)]
        cy, cx = rows.mean() / ELA_GRID, cols.mean() / ELA_GRID
        result["hot_region_box_xyxy"] = box
        result["hot_region"] = REGIONS[min(2, int(cy * 3))][min(2, int(cx * 3))]
    localized = 0 < len(hot) <= 0.25 * blocks.size and result["max_block_vs_median"] >= ELA_HOT
    result["localized_anomaly"] = bool(localized)
    result["interpretation"] = (
        f"A {result.get('hot_region')} region ({result['hot_blocks']} blocks) has an error level "
        f"{result['max_block_vs_median']}x the rest of the image: it has a different compression history, "
        "which is typical of a pasted or edited area." if localized else
        "Error levels are similar across the image: no sign of a locally edited area.")
    # save a visible ELA map for the report
    ELA_DIR.mkdir(parents=True, exist_ok=True)
    heat = np.clip(diff * (255.0 / max(1.0, np.percentile(diff, 99.5))), 0, 255).astype(np.uint8)
    out = ELA_DIR / f"{case_id}_{path.stem}_ela.png"
    Image.fromarray(heat).convert("RGB").save(out)
    result["ela_map"] = out.relative_to(LAB_DIR).as_posix() if out.is_relative_to(LAB_DIR) else str(out)
    return result


@_safe
def error_level_analysis(case_id: str) -> str:
    """Error Level Analysis of every JPEG image: re-compress it and find regions whose compression history
    differs from the rest (a sign of pasting or local editing). Not meaningful for PNG or AI images."""
    case = load_case(case_id)
    results = []
    for media, path in _images(case):
        if not path.exists():
            results.append({"file": media["file"], "error": "file is missing"})
        elif path.suffix.lower() not in (".jpg", ".jpeg"):
            results.append({"file": media["file"], "skipped": "ELA only works on JPEG files (this file is "
                                                              f"{path.suffix.upper()[1:]}, lossless)"})
        else:
            results.append(_ela(path, case["case_id"]))
    if not results:
        return _json({"case_id": case["case_id"], "note": "no images in this case"})
    return _json({"case_id": case["case_id"], "results": results,
                  "limits": "High-contrast edges and heavy re-compression can also raise error levels; "
                            "ELA points where to look, it does not prove editing on its own."})


# ---------------------------------------------------------------------------- 3. reverse image search (local)
def _dhash(path: Path, size: int = 16) -> np.ndarray:
    img = Image.open(path).convert("L").resize((size + 1, size))
    a = np.asarray(img, dtype=float)
    return (a[:, 1:] > a[:, :-1]).flatten()


def _search(case: dict) -> list[dict]:
    index = json.loads((ARCHIVE_DIR / "index.json").read_text(encoding="utf-8")) if \
        (ARCHIVE_DIR / "index.json").exists() else []
    claimed, results = _claimed(case), []
    for media, path in _images(case):
        if not path.exists():
            continue
        h = _dhash(path)
        matches = []
        for entry in index:
            similarity = round(100 * float((_dhash(ARCHIVE_DIR / entry["file"]) == h).mean()), 1)
            if similarity >= 80:       # unrelated images score about 60-73%
                m = {**entry, "similarity_percent": similarity,
                     "match": "near-identical copy" if similarity >= 93 else "same scene with changes"}
                if claimed:
                    m["days_before_claimed_date"] = (claimed - date.fromisoformat(entry["first_seen"])).days
                matches.append(m)
        matches.sort(key=lambda m: m["first_seen"])
        results.append({"file": media["file"], "matches": matches,
                        "earliest_known_copy": matches[0]["first_seen"] if matches else None})
    return results


@_safe
def reverse_image_search(case_id: str) -> str:
    """Search the reference archive for earlier copies of each image (perceptual hash similarity),
    to find where and when the picture first appeared."""
    case = load_case(case_id)
    if not _images(case):
        return _json({"case_id": case["case_id"], "note": "no images to search"})
    return _json({"case_id": case["case_id"], "archive_size": len(list(ARCHIVE_DIR.glob("*.jpg"))),
                  "results": _search(case),
                  "limits": "Searches only this lab's local archive (a stand-in for Google Lens / TinEye). "
                            "No match does not prove the image is new."})


# ---------------------------------------------------------------------------- 4. audio / video
@_safe
def analyze_audio_video(case_id: str) -> str:
    """Return the deepfake-detector report and transcript for audio or video evidence in the case."""
    case = load_case(case_id)
    av = [m for m in case.get("media", []) if m.get("type") in ("audio", "video")]
    if not av:
        return _json({"case_id": case["case_id"], "note": "no audio or video in this case; use the image tools"})
    text = " ".join(m.get("transcript", "") for m in av).lower()
    return _json({"case_id": case["case_id"], "media": [{k: v for k, v in m.items()} for m in av],
                  "detector_report": case.get("detector_report", "no detector report supplied"),
                  "pressure_phrases_found": [w for w in PRESSURE_WORDS if w in text],
                  "context": case.get("context")})


# ---------------------------------------------------------------------------- 5. evidence score
@_safe
def compute_evidence_score(case_id: str) -> str:
    """Independent, rule-based manipulation-risk score (0-100) and verdict, computed by Python from the raw
    outputs of all tools (not from what the agents wrote). A decision aid, not proof."""
    case = load_case(case_id)
    indicators = []

    def add(name, points, evidence):
        indicators.append({"indicator": name, "points": points, "evidence": evidence})

    for img in _metadata(case):
        for flag in img.get("flags", []):
            key = flag.split(":")[0]
            points = {"AI_GENERATOR_SIGNATURE": 45, "EDITING_SOFTWARE": 20, "OLD_CAPTURE_DATE": 20,
                      "NO_CAMERA_METADATA": 10, "MODIFIED_AFTER_CAPTURE": 5}.get(key, 0)
            if points:
                add(key, points, flag.split(": ", 1)[-1])
    for media, path in _images(case):
        if path.exists() and path.suffix.lower() in (".jpg", ".jpeg"):
            ela = _ela(path, case["case_id"])
            if ela["localized_anomaly"]:
                add("LOCALIZED_ELA_ANOMALY", 30, ela["interpretation"])
    for result in _search(case):
        older = [m for m in result["matches"] if m.get("days_before_claimed_date", 0) > 30]
        if older:
            m = older[0]
            add("OLDER_COPY_FOUND", 35, f"{m['similarity_percent']}% similar image published {m['first_seen']} by "
                                        f"{m['source']} ({m['days_before_claimed_date']} days before the claim)")
    report = case.get("detector_report") or {}
    p = report.get("synthetic_speech_probability")
    if p is not None:
        add("SYNTHETIC_SPEECH", 45 if p >= 0.8 else 20 if p >= 0.5 else 0, f"detector probability {p}")
    text = " ".join(m.get("transcript", "") for m in case.get("media", [])).lower()
    pressure = [w for w in PRESSURE_WORDS if w in text]
    if pressure:
        add("SOCIAL_ENGINEERING_PRESSURE", 10, "pressure phrases: " + ", ".join(pressure))

    names = {i["indicator"] for i in indicators}
    risk = min(100, sum(i["points"] for i in indicators))
    if "AI_GENERATOR_SIGNATURE" in names:
        verdict = "AI-GENERATED"
    elif "SYNTHETIC_SPEECH" in names and p is not None and p >= 0.8:
        verdict = "SYNTHETIC VOICE (DEEPFAKE AUDIO)"
    elif "LOCALIZED_ELA_ANOMALY" in names or ("EDITING_SOFTWARE" in names and "OLDER_COPY_FOUND" in names):
        verdict = "MANIPULATED / EDITED"
    elif names & {"OLDER_COPY_FOUND", "OLD_CAPTURE_DATE"}:
        verdict = "AUTHENTIC MEDIA, MISLEADING CONTEXT"
    elif risk < 20:
        verdict = "AUTHENTIC (no manipulation found)"
    else:
        verdict = "INCONCLUSIVE"
    kinds = {i["indicator"] for i in indicators if i["points"] >= 20}
    confidence = "high" if len(kinds) >= 2 else "medium" if len(kinds) == 1 else "low"
    return _json({"case_id": case["case_id"], "manipulation_risk_score": risk, "verdict": verdict,
                  "confidence": confidence, "indicators": indicators,
                  "note": "Rule-based decision aid computed from the tool outputs; it is not proof on its own."})


ALL_TOOLS = [list_cases, get_case_file, extract_metadata, error_level_analysis, reverse_image_search,
             analyze_audio_video, compute_evidence_score]


# ---------------------------------------------------------------------------- your own image
def create_custom_case(image_path: str, claim: str, claimed_date: str | None = None) -> str:
    """Make a case from the user's own image (used by investigate.py --image). Returns the new case id."""
    src = Path(image_path.strip().strip('"')).expanduser()
    if not src.exists() or not src.is_file():
        raise CaseError(f"Image not found: {image_path}")
    if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
        raise CaseError("Use a .jpg, .jpeg, .png or .webp image.")
    try:
        Image.open(src).verify()
    except Exception:  # noqa: BLE001
        raise CaseError(f"'{src.name}' is not a readable image.") from None
    if not claim or not claim.strip():
        raise CaseError("Describe the claim to verify, e.g. --claim \"Photo of today's protest in Delhi\".")
    slug = re.sub(r"[^a-z0-9_]+", "_", src.stem.lower()).strip("_")[:30] or "image"
    case_id = f"custom_{slug}"
    folder = CASES_DIR / case_id
    folder.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, folder / src.name)
    case = {"case_id": case_id, "title": f"Your image: {src.name}", "claim": claim.strip(),
            "claimed_date": claimed_date or date.today().isoformat(), "claimed_place": "not given",
            "submitted_by": "you", "posted_by": {"account": "not given"},
            "media": [{"file": src.name, "type": "image"}]}
    (folder / "case.json").write_text(json.dumps(case, indent=2), encoding="utf-8")
    return case_id
