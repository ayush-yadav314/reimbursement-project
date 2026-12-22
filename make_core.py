import json

nb = json.load(open("ayushyadav.ipynb", encoding="utf-8"))
parts = []
for cell in nb["cells"]:
    s = "".join(cell["source"])
    if cell["cell_type"] != "code" or s.startswith("%pip"):
        continue
    if "def submit_claim" in s:
        parts.append(s.split("example = dict")[0])
    elif any(k in s for k in ("load_dotenv()", "POLICY = {", "def check_receipts", "def evaluate")):
        parts.append(s.split("RESULTS = [evaluate")[0])

open("agent_core.py", "w", encoding="utf-8").write("\n\n".join(parts))