import json
import re
from typing import Any, Dict


def parse_json_from_response(text: str) -> Dict[str, Any]:
    match = re.search(r"```(?:json)?\s*({.*?})\s*```", text, re.S)
    if match:
        json_str = match.group(1)
    else:
        start = text.find("{")
        end = text.rfind("}")
        if start != -1 and end != -1:
            json_str = text[start : end + 1]
        else:
            json_str = text
    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return {}


