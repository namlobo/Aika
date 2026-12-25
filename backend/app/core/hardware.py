from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class HardwareProfile:
    device: str
    asr_compute_type: str
    cpu_count: int
    gpu_detected: bool
    gpu_name: str | None = None


def detect_hardware() -> HardwareProfile:
    """Detect local GPU/CPU capabilities and select safe quantized defaults."""
    cpu_count = os.cpu_count() or 1
    nvidia_smi = shutil.which("nvidia-smi")
    if nvidia_smi:
        try:
            out = subprocess.check_output(
                [nvidia_smi, "--query-gpu=name", "--format=csv,noheader"],
                stderr=subprocess.DEVNULL,
                text=True,
                timeout=2,
            ).strip()
            if out:
                return HardwareProfile(
                    device="cuda",
                    asr_compute_type="float16",
                    cpu_count=cpu_count,
                    gpu_detected=True,
                    gpu_name=out.splitlines()[0].strip(),
                )
        except Exception:
            pass

    return HardwareProfile(
        device="cpu",
        asr_compute_type="int8",
        cpu_count=cpu_count,
        gpu_detected=False,
        gpu_name=None,
    )
