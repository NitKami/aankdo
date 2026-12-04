import os
import tempfile

# Use a throwaway data folder and no AI key for tests
os.environ["AANKDO_DATA_DIR"] = tempfile.mkdtemp(prefix="aankdo-test-")
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "false"

# A tiny stand-in for the React build, so the static-file serving is tested too
_static = tempfile.mkdtemp(prefix="aankdo-static-")
os.makedirs(os.path.join(_static, "assets"))
with open(os.path.join(_static, "index.html"), "w") as f:
    f.write("<!doctype html><div id=root></div>")
with open(os.path.join(_static, "assets", "index-abc123.js"), "w") as f:
    f.write("console.log(1)")
os.environ["AANKDO_STATIC_DIR"] = _static
