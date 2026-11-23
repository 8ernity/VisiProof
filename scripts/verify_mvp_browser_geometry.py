"""Check fresh browser DOM measurements against independently measured mask geometry.

Collect phase-d-geometry.json and phase-d-headers.json with the documented browser
walkthrough; this verifier does not launch a browser or substitute for a fresh capture.
"""
import argparse
import json
from pathlib import Path


def check_geometry(fixture, samples):
    largest_error = 0.0
    for sample in samples:
        image = sample["image"]
        assert sample["maskLoaded"], "Mask did not load"
        assert sample["natural"] == {"width": fixture["width"], "height": fixture["height"]}
        for overlay in (sample["mask"], sample["svg"]):
            error = max(abs(image[key] - overlay[key]) for key in ("x", "y", "width", "height"))
            assert error < 0.75, (sample["viewport"], "overlay rectangle", error)
            largest_error = max(largest_error, error)
        assert len(sample["boxes"]) == len(fixture["instances"])
        for displayed, expected in zip(sample["boxes"], fixture["instances"]):
            x, y, width, height = expected["bbox_xywh"]
            assert displayed["source"] == [x, y, width, height]
            projected = {"x": image["x"] + x * image["width"] / fixture["width"],
                         "y": image["y"] + y * image["height"] / fixture["height"],
                         "width": width * image["width"] / fixture["width"],
                         "height": height * image["height"] / fixture["height"]}
            error = max(abs(value - displayed["rect"][key]) for key, value in projected.items())
            assert error < 0.75, (sample["viewport"], expected["instance_id"], error)
            largest_error = max(largest_error, error)
    assert {(s["viewport"]["width"], s["viewport"]["height"]) for s in samples} >= {(1280, 720), (768, 1024), (390, 844)}
    return largest_error


def check_headers(samples):
    for sample in samples:
        viewport, controls = sample["viewport"], sample["controls"]
        assert sample["documentWidth"] <= viewport["width"] + 1
        assert len(controls) >= 4
        for index, control in enumerate(controls):
            box = control["rect"]
            assert control["name"]
            assert box["left"] >= 0 and box["right"] <= viewport["width"] + 0.5
            assert box["top"] >= 0 and box["bottom"] <= viewport["height"] + 0.5
            if viewport["width"] < 640:
                assert min(box["width"], box["height"]) >= 43.9
            for other in controls[index + 1:]:
                second = other["rect"]
                horizontal = min(box["right"], second["right"]) - max(box["left"], second["left"])
                vertical = min(box["bottom"], second["bottom"]) - max(box["top"], second["top"])
                assert min(horizontal, vertical) <= 0.5, "Header controls overlap"
    assert {s["viewport"]["width"] for s in samples} >= {320, 360, 390, 768}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_dir", type=Path)
    directory = parser.parse_args().evidence_dir
    fixture = json.loads((directory / "geometry-fixture.json").read_text())
    geometry = json.loads((directory / "phase-d-geometry.json").read_text())
    headers = json.loads((directory / "phase-d-headers.json").read_text())
    error = check_geometry(fixture, geometry)
    check_headers(headers)
    print(json.dumps({"geometry_viewports": len(geometry), "header_viewports": len(headers),
                      "maximum_geometry_error_px": round(error, 6), "status": "PASS"}))
