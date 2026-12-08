"""Create the evidence files for the investigation cases (run once: python data/make_evidence.py).

All media is SYNTHETIC and all people, companies and newspapers are FICTIONAL. The images are drawn with
Pillow, but they carry REAL forensic traces that the tools measure for real:
  case_001  an old photo (camera EXIF from 2015) re-shared as "today"      -> out-of-context reuse
  case_002  a road photo with a pasted shark, saved by Photoshop            -> splicing (ELA hotspot)
  case_003  a "photo" with Stable Diffusion generation parameters in it     -> AI-generated
  case_004  a CEO voice note (audio is described, detector results given)   -> voice-clone fraud
The archive/ folder plays the role of a reverse-image-search index (older copies of some images).
"""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, PngImagePlugin

ROOT = Path(__file__).resolve().parent
rng = np.random.default_rng(7)


def texture(img: Image.Image, strength: int) -> Image.Image:
    """Add camera-like noise so JPEG compression leaves measurable error levels."""
    arr = np.asarray(img).astype(np.int16) + rng.normal(0, strength, (img.height, img.width, 3)).astype(np.int16)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def jpeg_roundtrip(img: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def exif(make=None, model=None, taken=None, software=None, modified=None) -> bytes:
    e = Image.Exif()
    if make: e[0x010F] = make
    if model: e[0x0110] = model
    if software: e[0x0131] = software
    if modified: e[0x0132] = modified
    if taken:
        e[0x0132] = modified or taken
        e.get_ifd(0x8769)[0x9003] = taken      # DateTimeOriginal
    return e.tobytes()


def street_flood() -> Image.Image:
    img = Image.new("RGB", (640, 427), (150, 170, 190))
    d = ImageDraw.Draw(img)
    for i, x in enumerate(range(0, 640, 80)):                       # buildings
        h = 120 + (i * 37) % 110
        d.rectangle([x + 4, 260 - h, x + 72, 260], fill=(110 + i * 9 % 60, 100, 95 + i * 13 % 50))
        for wy in range(270 - h, 250, 22):
            d.rectangle([x + 14, wy, x + 26, wy + 10], fill=(230, 220, 160))
    d.rectangle([0, 255, 640, 427], fill=(70, 95, 120))              # flood water
    for y in range(270, 427, 14):
        d.line([0, y, 640, y + 3], fill=(95, 120, 145), width=2)
    d.rectangle([250, 300, 330, 340], fill=(180, 40, 40))           # half-submerged car
    return texture(img, 9)


def road_scene() -> Image.Image:
    img = Image.new("RGB", (640, 427), (160, 190, 220))
    d = ImageDraw.Draw(img)
    d.polygon([(0, 427), (640, 427), (390, 190), (250, 190)], fill=(85, 85, 90))       # road
    d.rectangle([0, 190, 640, 200], fill=(90, 130, 80))
    for y in range(210, 427, 40):
        d.rectangle([316, y, 324, y + 18], fill=(230, 230, 230))                       # lane marks
    d.rectangle([0, 300, 640, 427], fill=(80, 100, 115))                               # flood water
    return texture(img, 8)


def shark_patch() -> Image.Image:
    patch = Image.new("RGB", (170, 90), (80, 100, 115))
    d = ImageDraw.Draw(patch)
    d.polygon([(5, 60), (60, 35), (120, 40), (165, 55), (120, 70), (60, 72)], fill=(60, 66, 75))   # body
    d.polygon([(70, 36), (92, 2), (100, 38)], fill=(55, 60, 70))                                   # dorsal fin
    return texture(patch, 8)


def collapsed_building() -> Image.Image:
    """'AI-looking' image: smooth gradients, no sensor noise."""
    w, h = 640, 427
    y = np.linspace(0, 1, h)[:, None]
    x = np.linspace(0, 1, w)[None, :]
    sky = np.stack([200 - 60 * y + 0 * x, 170 - 50 * y + 0 * x, 150 - 30 * y + 0 * x], axis=-1)
    img = Image.fromarray(np.clip(sky, 0, 255).astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.polygon([(180, 427), (230, 200), (300, 170), (360, 240), (420, 230), (470, 427)], fill=(120, 110, 105))
    for i in range(14):
        cx, cy = 200 + i * 20, 330 + (i * 17) % 60
        d.ellipse([cx - 25, cy - 12, cx + 25, cy + 12], fill=(140 - i, 130 - i, 120))
    return img


def main():
    cases, archive = ROOT / "cases", ROOT / "archive"
    for folder in ("case_001", "case_002", "case_003", "case_004"):
        (cases / folder).mkdir(parents=True, exist_ok=True)
    archive.mkdir(exist_ok=True)

    # ---------- case_001: real photo from 2015, reshared as "today"
    flood = street_flood()
    flood.save(cases / "case_001" / "flood_street.jpg", "JPEG", quality=92,
               exif=exif("Canon", "Canon EOS 1300D", "2015:12:02 09:14:33"))
    jpeg_roundtrip(flood.resize((480, 320)), 80).save(archive / "harbourcity_times_2015_flood.jpg", "JPEG", quality=80)

    # ---------- case_002: road photo + pasted shark, re-saved in Photoshop
    road = road_scene()
    road.save(archive / "stock_highway_2019.jpg", "JPEG", quality=90)
    base = jpeg_roundtrip(road, 60)                      # the forger used a heavily compressed copy
    patch = shark_patch()
    base.paste(patch, (230, 300))                        # the pasted shark has a different JPEG history
    base.save(cases / "case_002" / "shark_highway.jpg", "JPEG", quality=95,
              exif=exif("Nikon", "Nikon D3500", "2019:06:14 16:02:10", "Adobe Photoshop 25.0 (Windows)",
                        "2026:11:30 23:41:05"))

    # ---------- case_003: AI-generated image with generator parameters
    info = PngImagePlugin.PngInfo()
    info.add_text("parameters", "photo of a collapsed building in a city, dust, dramatic light, 8k, realistic\n"
                                "Negative prompt: cartoon, blurry\nSteps: 30, Sampler: DPM++ 2M Karras, CFG scale: 7, "
                                "Seed: 3071644251, Size: 640x427, Model: sdxl_base_1.0")
    info.add_text("Software", "Stable Diffusion WebUI")
    collapsed_building().save(cases / "case_003" / "building_collapse.png", "PNG", pnginfo=info)

    # ---------- archive index (what the local "reverse image search" knows)
    index = [
        {"file": "harbourcity_times_2015_flood.jpg", "first_seen": "2015-12-02",
         "source": "Harbourcity Times photo archive (fictional newspaper)",
         "caption": "Waterlogged market street after record rainfall, 2 December 2015"},
        {"file": "stock_highway_2019.jpg", "first_seen": "2019-06-20",
         "source": "OpenRoads stock photo library (fictional)", "caption": "Flooded highway near the coast, June 2019"},
    ]
    (archive / "index.json").write_text(json.dumps(index, indent=2), encoding="utf-8")

    # ---------- case files (what the person asking us submitted)
    for case in CASES:
        (cases / case["case_id"] / "case.json").write_text(json.dumps(case, indent=2, ensure_ascii=False),
                                                         encoding="utf-8")
    print("Evidence created in", ROOT)


CASES = [
    {
        "case_id": "case_001", "title": "\"Harbourcity floods today\" street photo",
        "claim": "Photo shows the Harbourcity market street flooded TODAY after this morning's rain.",
        "claimed_date": "2026-12-08", "claimed_place": "Harbourcity (fictional city)",
        "submitted_by": "A reader who received it in a neighbourhood WhatsApp group",
        "posted_by": {"account": "@harbour_updates_live", "account_age_days": 41, "followers": 8200,
                      "note": "posts many unattributed 'breaking' photos"},
        "media": [{"file": "flood_street.jpg", "type": "image"}],
    },
    {
        "case_id": "case_002", "title": "Shark swimming on a flooded highway",
        "claim": "A shark was filmed swimming on the coastal highway after last night's cyclone.",
        "claimed_date": "2026-12-01", "claimed_place": "Coastal Highway 7 (fictional)",
        "submitted_by": "A local TV newsroom asking whether to air it",
        "posted_by": {"account": "@storm_chaser_x", "account_age_days": 1900, "followers": 156000,
                      "note": "large account; has posted dramatic weather photos before"},
        "media": [{"file": "shark_highway.jpg", "type": "image"}],
    },
    {
        "case_id": "case_003", "title": "\"Building collapse this morning\" photo",
        "claim": "Photo of an apartment building that collapsed this morning in the city centre.",
        "claimed_date": "2026-12-05", "claimed_place": "Riverton city centre (fictional)",
        "submitted_by": "A fact-checking desk; the image is trending with 40,000 shares",
        "posted_by": {"account": "@riverton_alerts", "account_age_days": 12, "followers": 960,
                      "note": "new account, no other photos, no location details"},
        "media": [{"file": "building_collapse.png", "type": "image"}],
    },
    {
        "case_id": "case_004", "title": "CEO voice note asking for an urgent transfer",
        "claim": "Voice note from Nimbus Logistics' CEO asking the finance team to pay a new vendor today.",
        "claimed_date": "2026-12-07", "claimed_place": "Nimbus Logistics (fictional company)",
        "submitted_by": "The finance manager of Nimbus Logistics, before making the payment",
        "posted_by": {"account": "WhatsApp message from an unknown number (+44 ...)",
                      "note": "the number is not in the company directory"},
        "media": [{"file": "voice_note.ogg", "type": "audio", "available": False,
                   "transcript": "Hi, it's Arjun. I'm in a meeting with the auditors, so I can't talk. Please "
                                 "transfer 48 lakh rupees to the new vendor account I'm sending now. It's urgent "
                                 "and confidential; don't discuss it with anyone until I'm back."}],
        "context": "Company calendar: the CEO was on a flight to Singapore at the time the voice note was sent.",
        "detector_report": {
            "source": "external audio deepfake detector (SIMULATED values supplied with this lab case)",
            "synthetic_speech_probability": 0.91,
            "observations": ["no breathing sounds between sentences", "unnaturally flat pitch (prosody)",
                             "spectral artefacts between 4 and 8 kHz typical of voice-cloning vocoders"],
        },
    },
]


if __name__ == "__main__":
    main()
