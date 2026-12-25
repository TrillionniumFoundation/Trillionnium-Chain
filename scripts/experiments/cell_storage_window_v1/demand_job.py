"""Print the exact standalone NumPy program used for demand scheduling."""
from pathlib import Path

here = Path(__file__).resolve().parent
source, sep, _ = (here / "placement.py").read_text().partition('if __name__ == "__main__":')
program = (here / "demand.py").read_text()
line = "from placement import GROUPS, distribution, tail\n"
if not sep or program.count(line) != 1:
    raise ValueError("input shape mismatch")
job = source + program.replace(line, "")
compile(job, "demand_job_body.py", "exec")
print(job, end="")
