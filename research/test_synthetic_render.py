import sys
from pathlib import Path
import pandas as pd

# Add src to path
sys.path.insert(0, str(Path("research/code-based-synthetic").resolve()))
from src.render import render_bar
from src.qa_templates import generate_grounded_qa

csv_path = Path("research/code-based-synthetic/data/covid-19-dataset/country_wise_latest.csv")
df = pd.read_csv(csv_path)
grouped = df.groupby("WHO Region")["New recovered"].sum().reset_index()

out_img = Path("research/synthetic_test_bar.png")
render_bar(
    labels=grouped["WHO Region"],
    values=grouped["New recovered"],
    xlabel="WHO Region",
    ylabel="New Recovered",
    title="New Recovered by WHO Region",
    path=str(out_img)
)
print(f"Rendered bar chart to: {out_img.resolve()}, size: {out_img.stat().st_size} bytes")

qa_pairs = generate_grounded_qa(grouped, max_pairs=3, seed=123)
for i, qa in enumerate(qa_pairs):
    print(f"QA {i+1}: Q='{qa['question']}' A='{qa['answer']}' Op={qa['meta']['op']}")
