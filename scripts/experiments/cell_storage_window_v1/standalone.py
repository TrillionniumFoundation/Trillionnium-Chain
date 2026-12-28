"""Render one reproducible CPU job containing only these two simulation sources."""
from pathlib import Path

here = Path(__file__).resolve().parent
base, sep, _ = (here / "window.py").read_text().partition('if __name__ == "__main__":')
job = (here / "particles.py").read_text()
line = "from window import Release, integer, metrics\n"
if not sep or job.count(line) != 1:
    raise ValueError("unexpected input layout")
text = base + job.replace(line, "")
compile(text, "retrieval_study.py", "exec")
print(text, end="")
