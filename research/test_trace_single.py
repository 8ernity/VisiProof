import sys
from pathlib import Path
from trace_tasks.tasks.registry import create_task

task_id = "task_charts__single_series__order_statistic_label"
print(f"Creating task: {task_id}")
task = create_task(task_id)
print(f"Task created: {task.task_id}, domain: {task.domain}")

print("Generating task instance with seed 42...")
output = task.generate(instance_seed=42, params={}, max_attempts=5)
print(f"Prompt: {output.prompt}")
print(f"Answer GT: {output.answer_gt}")
print(f"Annotation GT: {output.annotation_gt}")
print(f"Image: size={output.image.size}, format={output.image.format}, mode={output.image.mode}")
print(f"Trace payload keys: {list(output.trace_payload.keys())}")

out_path = Path("research/trace_test_output.png")
output.image.save(out_path)
print(f"Saved image to: {out_path.resolve()}")
