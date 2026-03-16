from __future__ import annotations

import importlib
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Optional

_PROTO_MODULE: Optional[ModuleType] = None


def load_messages_module() -> ModuleType:
    global _PROTO_MODULE
    if _PROTO_MODULE is not None:
        return _PROTO_MODULE

    root_dir = Path(__file__).resolve().parent
    proto_file = root_dir / "messages.proto"
    output_dir = Path(tempfile.gettempdir()) / "rabbitmq_qt_proto_generated"
    output_dir.mkdir(parents=True, exist_ok=True)

    subprocess.run(
        [
            sys.executable,
            "-m",
            "grpc_tools.protoc",
            f"-I{root_dir}",
            f"--python_out={output_dir}",
            str(proto_file),
        ],
        check=True,
        capture_output=True,
        text=True,
    )

    sys.path.insert(0, str(output_dir))
    _PROTO_MODULE = importlib.import_module("messages_pb2")
    return _PROTO_MODULE
