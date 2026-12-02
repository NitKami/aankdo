import os
import tempfile

# Use a throwaway data folder and no AI key for tests
os.environ["AANKDO_DATA_DIR"] = tempfile.mkdtemp(prefix="aankdo-test-")
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "false"
