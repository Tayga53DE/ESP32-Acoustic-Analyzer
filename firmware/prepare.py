Import("env")
import runpy
from pathlib import Path

project = Path(env.subst("$PROJECT_DIR"))
runpy.run_path(str(project / "keygen.py"))["create_key"](project)
