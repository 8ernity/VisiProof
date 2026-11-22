import sys
from pathlib import Path

# Add gauge dataset dir to path
sys.path.insert(0, str(Path("research/grip/Dataset/gauge_reading_dataset_3000").resolve()))
from generate_gauge_reading_dataset import make_scene, render
from validate_gauge_dataset import rendered_needle_issues, expected_answer
from PIL import Image

out_dir = Path("research/grip_output_test")
out_dir.mkdir(exist_ok=True)
img_path = out_dir / "gauge_reading_0001.png"

scene = make_scene(1)
render(scene, img_path)
print(f"Generated gauge scene 1: {scene['instrument_type']}, reading: {scene['needle_value']} {scene['unit']}")
print(f"Image saved to: {img_path.resolve()}, size: {img_path.stat().st_size} bytes")

print("\n--- 5-LEVEL QUESTIONS & GROUND TRUTH ---")
for q in scene["questions"]:
    print(f"L{q['difficulty_level']} [{q['question_type']}]: {q['question_text']}")
    print(f"   Answer: {q['ground_truth']}")

# Validate rendered image
img = Image.open(img_path)
issues = rendered_needle_issues(img, scene)
print(f"\n--- INDEPENDENT PIXEL VALIDATION ---")
print(f"Rendered needle issues: {issues if issues else 'NONE (100% Validated!)'}")

# Validate answers independently
print(f"\n--- INDEPENDENT ANSWER VALIDATION ---")
all_matched = True
for q in scene["questions"]:
    expected = expected_answer(scene, q)
    match = expected == q["ground_truth"]
    print(f"L{q['difficulty_level']}: Expected='{expected}' GroundTruth='{q['ground_truth']}' Match={match}")
    if not match:
        all_matched = False
print(f"All 5 levels independently recomputed and matched: {all_matched}")
