import os
import sys
import importlib

_redisum_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# Ensure redisum root is FIRST in sys.path so its utils.py is found
# before any other package named "utils" on the path
if _redisum_root in sys.path:
    sys.path.remove(_redisum_root)
sys.path.insert(0, _redisum_root)

# If a conflicting 'utils' module was already loaded (from a parent project),
# force re-resolve from redisum
if 'utils' in sys.modules:
    _utils_file = getattr(sys.modules['utils'], '__file__', '')
    if _utils_file and 'redisum' not in _utils_file:
        del sys.modules['utils']

from .client import Preciz
from summarizer.llm_client import StreamChunk, ToolEvent, FinalResponse, _call_llm_json

__all__ = ["Preciz", "StreamChunk", "ToolEvent", "FinalResponse", "_call_llm_json"]
