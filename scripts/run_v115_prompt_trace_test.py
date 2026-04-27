from __future__ import annotations

from pathlib import Path
from typing import Any

from scripts.common import ENGINE_ROOT
from scripts.run_v112_prompt_trace_test import run_prompt_trace_test

WORKSPACE_ROOT = ENGINE_ROOT.parent
TEST_ROOT = WORKSPACE_ROOT / "test" / "v1.1.5-test"
PROJECT_ID = "v115_prompt_trace_test"


def run_v115_prompt_trace_test() -> dict[str, Any]:
    return run_prompt_trace_test(
        test_root=TEST_ROOT,
        project_id=PROJECT_ID,
        version_label="v1.1.5",
        bootstrap_title="v1.1.5 提示词追踪测试项目",
    )