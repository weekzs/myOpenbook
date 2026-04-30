from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Optional

import requests

from .transcript import TranscriptSegment

API_BASE_URL = "https://member.bilibili.com/x/bcut/rubick-interface"
API_REQ_UPLOAD = API_BASE_URL + "/resource/create"
API_COMMIT_UPLOAD = API_BASE_URL + "/resource/create/complete"
API_CREATE_TASK = API_BASE_URL + "/task"
API_QUERY_RESULT = API_BASE_URL + "/task/result"


class BcutASR:
    headers = {
        "User-Agent": "Bilibili/1.0.0 (https://www.bilibili.com)",
        "Content-Type": "application/json",
    }

    def __init__(self, poll_interval: float = 1.0, timeout_seconds: int = 3600):
        self.poll_interval = poll_interval
        self.timeout_seconds = timeout_seconds
        self.task_id: Optional[str] = None

    def transcribe(self, audio_path: str | Path) -> list[TranscriptSegment]:
        audio_file = Path(audio_path)
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
        file_binary = audio_file.read_bytes()
        if not file_binary:
            raise ValueError("Audio file is empty")

        download_url = self._upload(file_binary, audio_file.name)
        self.task_id = self._create_task(download_url)
        started = time.time()
        while True:
            task_resp = self._result(self.task_id)
            if task_resp.get("state") == 4:
                break
            if time.time() - started > self.timeout_seconds:
                raise TimeoutError(f"Bcut ASR timed out: task_id={self.task_id}")
            time.sleep(self.poll_interval)

        raw_result = task_resp.get("result")
        if not raw_result:
            raise RuntimeError(f"Bcut ASR returned no result: task_id={self.task_id}")
        data = json.loads(raw_result)
        return [
            TranscriptSegment(
                text=item.get("transcript", ""),
                start_ms=int(item.get("start_time", 0) or 0),
                end_ms=int(item.get("end_time", 0) or 0),
            )
            for item in data.get("utterances", [])
            if item.get("transcript")
        ]

    def _upload(self, file_binary: bytes, filename: str) -> str:
        payload = json.dumps(
            {
                "type": 2,
                "name": filename or "audio.mp3",
                "size": len(file_binary),
                "ResourceFileType": "mp3",
                "model_id": "8",
            }
        )
        resp = requests.post(API_REQ_UPLOAD, data=payload, headers=self.headers, timeout=15)
        resp.raise_for_status()
        data = resp.json()["data"]

        upload_urls = data["upload_urls"]
        per_size = data["per_size"]
        etags = []
        for index, upload_url in enumerate(upload_urls):
            start = index * per_size
            end = (index + 1) * per_size
            upload_resp = requests.put(
                upload_url,
                data=file_binary[start:end],
                headers=self.headers,
                timeout=30,
            )
            upload_resp.raise_for_status()
            etag = upload_resp.headers.get("Etag")
            if etag:
                etags.append(etag)

        commit_payload = json.dumps(
            {
                "InBossKey": data["in_boss_key"],
                "ResourceId": data["resource_id"],
                "Etags": ",".join(etags),
                "UploadId": data["upload_id"],
                "model_id": "8",
            }
        )
        commit_resp = requests.post(
            API_COMMIT_UPLOAD,
            data=commit_payload,
            headers=self.headers,
            timeout=15,
        )
        commit_resp.raise_for_status()
        return commit_resp.json()["data"]["download_url"]

    def _create_task(self, download_url: str) -> str:
        resp = requests.post(
            API_CREATE_TASK,
            json={"resource": download_url, "model_id": "8"},
            headers=self.headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["data"]["task_id"]

    def _result(self, task_id: str) -> dict:
        resp = requests.get(
            API_QUERY_RESULT,
            params={"model_id": "8", "task_id": task_id},
            headers=self.headers,
            timeout=15,
        )
        resp.raise_for_status()
        return resp.json()["data"]
