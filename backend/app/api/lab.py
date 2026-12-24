from __future__ import annotations

import csv
import io
import json
import time
import wave
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, File, Form, HTTPException, Query, Request, UploadFile
from fastapi.responses import Response

from app.core.audio.asr_base import ASRAdapter, ASRUnavailableError
from app.core.eval.metrics import compute_wer_cer
from app.db.database import get_connection

router = APIRouter(prefix="/api/lab", tags=["speech-lab"])


def _extract_wav_pcm16(raw_bytes: bytes) -> tuple[bytes, int]:
    """Read WAV bytes and return (pcm16_bytes, sample_rate)."""
    try:
        with wave.open(io.BytesIO(raw_bytes), "rb") as wf:
            if wf.getsampwidth() != 2:
                raise HTTPException(status_code=400, detail="WAV audio must be 16-bit PCM")
            sample_rate = wf.getframerate()
            frames = wf.readframes(wf.getnframes())
            return frames, sample_rate
    except wave.Error as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid WAV file (16kHz 16-bit PCM expected): {exc}"
        ) from exc


@router.get("/models")
async def list_lab_models(request: Request) -> list[dict[str, object]]:
    registry: dict[str, ASRAdapter] = request.app.state.asr_registry
    items: list[dict[str, object]] = []
    for model_id, adapter in registry.items():
        status = await adapter.health_check()
        items.append({"id": model_id, **status})
    return items


@router.post("/evaluate")
async def evaluate_audio(
    request: Request,
    file: UploadFile = File(...),
    models: str = Form(...),
    reference_transcript: str = Form(""),
    language: str = Form("en-IN"),
    error_tags: str = Form("[]"),
) -> dict[str, object]:
    registry: dict[str, ASRAdapter] = request.app.state.asr_registry
    selected_models = [m.strip() for m in models.split(",") if m.strip()]
    if not selected_models:
        raise HTTPException(status_code=400, detail="Select at least one ASR model")

    try:
        parsed_tags = json.loads(error_tags) if error_tags else []
        if not isinstance(parsed_tags, list):
            parsed_tags = []
    except json.JSONDecodeError:
        parsed_tags = [t.strip() for t in error_tags.split(",") if t.strip()]

    raw_bytes = await file.read()
    pcm16_bytes, sample_rate = _extract_wav_pcm16(raw_bytes)
    filename = Path(file.filename or "sample.wav").name

    results: list[dict[str, object]] = []
    for model_id in selected_models:
        adapter = registry.get(model_id)
        if adapter is None:
            results.append(
                {
                    "model_id": model_id,
                    "error": f"Unknown ASR model '{model_id}'",
                }
            )
            continue

        t0 = time.perf_counter()
        try:
            tr = await adapter.transcribe_pcm16(
                pcm16_bytes, sample_rate=sample_rate, language=language
            )
            latency_ms = round((time.perf_counter() - t0) * 1000, 1)
            metrics = (
                asdict(compute_wer_cer(reference_transcript, tr.text))
                if reference_transcript.strip()
                else None
            )
            results.append(
                {
                    "model_id": model_id,
                    "transcript": tr.text,
                    "detected_language": tr.language,
                    "confidence": tr.confidence,
                    "uncertain": tr.uncertain,
                    "latency_ms": latency_ms,
                    "metrics": metrics,
                }
            )
        except ASRUnavailableError as exc:
            results.append(
                {
                    "model_id": model_id,
                    "error": str(exc),
                }
            )

    run_id = str(uuid4())
    now = datetime.now(timezone.utc).isoformat()
    conn = await get_connection(request.app.state.db_path)
    try:
        await conn.execute(
            """
            INSERT INTO eval_runs (id, audio_filename, language, reference_transcript, error_tags_json, results_json, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id,
                filename,
                language,
                reference_transcript,
                json.dumps(parsed_tags),
                json.dumps(results),
                now,
            ),
        )
        await conn.commit()
    finally:
        await conn.close()

    return {
        "id": run_id,
        "audio_filename": filename,
        "language": language,
        "reference_transcript": reference_transcript,
        "error_tags": parsed_tags,
        "results": results,
        "created_at": now,
    }


@router.get("/runs")
async def list_eval_runs(request: Request) -> list[dict[str, object]]:
    conn = await get_connection(request.app.state.db_path)
    try:
        cur = await conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT 50")
        rows = await cur.fetchall()
        return [
            {
                "id": r["id"],
                "audio_filename": r["audio_filename"],
                "language": r["language"],
                "reference_transcript": r["reference_transcript"],
                "error_tags": json.loads(r["error_tags_json"]),
                "results": json.loads(r["results_json"]),
                "created_at": r["created_at"],
            }
            for r in rows
        ]
    finally:
        await conn.close()


@router.get("/runs/export")
async def export_eval_runs(
    request: Request,
    format: str = Query(default="json", pattern="^(json|csv)$"),
) -> Response:
    runs = await list_eval_runs(request)
    if format == "json":
        return Response(
            content=json.dumps(runs, indent=2),
            media_type="application/json",
            headers={"Content-Disposition": "attachment; filename=aika_speech_eval.json"},
        )

    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "run_id",
            "audio_filename",
            "language",
            "error_tags",
            "model_id",
            "latency_ms",
            "wer",
            "cer",
            "confidence",
            "reference_transcript",
            "hypothesis_transcript",
        ]
    )
    for run in runs:
        tags = ";".join(run["error_tags"])  # type: ignore[arg-type]
        for res in run["results"]:  # type: ignore[attr-defined]
            metrics = res.get("metrics") or {}
            writer.writerow(
                [
                    run["id"],
                    run["audio_filename"],
                    run["language"],
                    tags,
                    res.get("model_id", ""),
                    res.get("latency_ms", ""),
                    metrics.get("wer", ""),
                    metrics.get("cer", ""),
                    res.get("confidence", ""),
                    run["reference_transcript"],
                    res.get("transcript", res.get("error", "")),
                ]
            )
    return Response(
        content=buf.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=aika_speech_eval.csv"},
    )


@router.delete("/runs/{run_id}")
async def delete_eval_run(run_id: str, request: Request) -> dict[str, bool]:
    conn = await get_connection(request.app.state.db_path)
    try:
        cur = await conn.execute("DELETE FROM eval_runs WHERE id = ?", (run_id,))
        await conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Evaluation run not found")
        return {"deleted": True}
    finally:
        await conn.close()
