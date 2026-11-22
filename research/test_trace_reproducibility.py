import hashlib
import json
from trace_tasks.tasks.registry import create_task

def run_seed(seed):
    task = create_task("task_charts__single_series__order_statistic_label")
    output = task.generate(instance_seed=seed, params={}, max_attempts=5)
    img_bytes = output.image.tobytes()
    img_hash = hashlib.sha256(img_bytes).hexdigest()
    return {
        "seed": seed,
        "prompt": output.prompt,
        "answer_type": output.answer_gt.type,
        "answer_val": output.answer_gt.value,
        "annotation_type": output.annotation_gt.type,
        "annotation_val": output.annotation_gt.value,
        "image_size": output.image.size,
        "image_hash": img_hash,
    }

print("Running seed 42 run 1...")
r1 = run_seed(42)
print("Running seed 42 run 2...")
r2 = run_seed(42)
print("Running seed 42 run 3...")
r3 = run_seed(42)
print("Running seed 100 run 1...")
r100 = run_seed(100)

print("\n--- SEED 42 RUN 1 vs RUN 2 ---")
print("Prompt matches:", r1["prompt"] == r2["prompt"])
print("Answer matches:", r1["answer_val"] == r2["answer_val"], f"({r1['answer_val']})")
print("Annotation matches:", r1["annotation_val"] == r2["annotation_val"])
print("Image hash matches:", r1["image_hash"] == r2["image_hash"], f"({r1['image_hash']})")

print("\n--- SEED 42 RUN 2 vs RUN 3 ---")
print("Prompt matches:", r2["prompt"] == r3["prompt"])
print("Answer matches:", r2["answer_val"] == r3["answer_val"])
print("Annotation matches:", r2["annotation_val"] == r3["annotation_val"])
print("Image hash matches:", r2["image_hash"] == r3["image_hash"])

print("\n--- SEED 42 vs SEED 100 ---")
print("Seed 42 Answer:", r1["answer_val"], "Seed 100 Answer:", r100["answer_val"])
print("Seed 42 Image Hash:", r1["image_hash"][:16])
print("Seed 100 Image Hash:", r100["image_hash"][:16])
print("Different hashes:", r1["image_hash"] != r100["image_hash"])
