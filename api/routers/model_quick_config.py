from __future__ import annotations

from typing import Optional

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, SecretStr

from open_notebook.ai.models import DefaultModels, Model
from open_notebook.database.repository import ensure_record_id, repo_query
from open_notebook.domain.credential import Credential

router = APIRouter(prefix="/model-quick-config", tags=["model-quick-config"])


class ModelQuickConfigRequest(BaseModel):
    base_url: str = Field(min_length=1)
    api_key: SecretStr
    model_name: str = Field(min_length=1)
    embedding_model_name: Optional[str] = None
    embedding_base_url: Optional[str] = None
    embedding_api_key: Optional[SecretStr] = None
    set_as_default: bool = True


class ModelQuickConfigResponse(BaseModel):
    success: bool
    message: str
    credential_id: Optional[str] = None
    language_model_id: Optional[str] = None
    embedding_model_id: Optional[str] = None


@router.post("/test", response_model=ModelQuickConfigResponse)
async def test_model_quick_config(request: ModelQuickConfigRequest):
    success, message = await _test_chat_model(
        request.base_url,
        request.api_key.get_secret_value(),
        request.model_name,
    )
    if not success:
        return ModelQuickConfigResponse(success=False, message=message)

    if request.embedding_model_name:
        embedding_base_url = request.embedding_base_url or request.base_url
        embedding_api_key = request.embedding_api_key or request.api_key
        emb_success, emb_message = await _test_embedding_model(
            embedding_base_url,
            embedding_api_key.get_secret_value(),
            request.embedding_model_name,
        )
        if not emb_success:
            return ModelQuickConfigResponse(
                success=False,
                message=f"Chat model ok, embedding test failed: {emb_message}",
            )
        message = f"{message}; embedding ok: {emb_message}"

    return ModelQuickConfigResponse(success=True, message=message)


@router.post("/apply", response_model=ModelQuickConfigResponse)
async def apply_model_quick_config(request: ModelQuickConfigRequest):
    test_result = await test_model_quick_config(request)
    if not test_result.success:
        return test_result

    try:
        credential = await _upsert_quick_credential(request)
        language_model = await _upsert_model(
            name=request.model_name,
            model_type="language",
            credential_id=str(credential.id),
        )
        embedding_model = None
        if request.embedding_model_name:
            embedding_model = await _upsert_model(
                name=request.embedding_model_name,
                model_type="embedding",
                credential_id=str(credential.id),
            )

        if request.set_as_default:
            defaults = await DefaultModels.get_instance()
            defaults.default_chat_model = str(language_model.id)
            defaults.default_transformation_model = str(language_model.id)
            defaults.large_context_model = str(language_model.id)
            defaults.default_tools_model = str(language_model.id)
            if embedding_model:
                defaults.default_embedding_model = str(embedding_model.id)
            await defaults.update()

        return ModelQuickConfigResponse(
            success=True,
            message="Model configuration saved and applied.",
            credential_id=str(credential.id),
            language_model_id=str(language_model.id),
            embedding_model_id=str(embedding_model.id) if embedding_model else None,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc))


async def _upsert_quick_credential(request: ModelQuickConfigRequest) -> Credential:
    base_url = request.base_url.rstrip("/")
    embedding_base_url = (
        request.embedding_base_url.rstrip("/") if request.embedding_base_url else None
    )
    name = f"Quick OpenAI Compatible ({base_url})"
    existing = await repo_query(
        """
        SELECT * FROM credential
        WHERE provider = 'openai_compatible'
        AND base_url = $base_url
        ORDER BY created ASC
        LIMIT 1
        """,
        {"base_url": base_url},
    )
    if existing:
        credential = await Credential.get(str(existing[0]["id"]))
        credential.name = name
        credential.modalities = ["language", "embedding"]
        credential.api_key = request.api_key
        credential.api_key_embedding = request.embedding_api_key
        credential.base_url = base_url
        credential.endpoint_embedding = embedding_base_url
    else:
        credential = Credential(
            name=name,
            provider="openai_compatible",
            modalities=["language", "embedding"],
            api_key=request.api_key,
            api_key_embedding=request.embedding_api_key,
            base_url=base_url,
            endpoint_embedding=embedding_base_url,
        )
    await credential.save()
    return credential


async def _upsert_model(name: str, model_type: str, credential_id: str) -> Model:
    existing = await repo_query(
        """
        SELECT * FROM model
        WHERE provider = 'openai_compatible'
        AND name = $name
        AND type = $type
        AND credential = $credential
        ORDER BY created ASC
        LIMIT 1
        """,
        {
            "name": name,
            "type": model_type,
            "credential": ensure_record_id(credential_id),
        },
    )
    if existing:
        model = Model(**existing[0])
        model.credential = credential_id
    else:
        model = Model(
            name=name,
            provider="openai_compatible",
            type=model_type,
            credential=credential_id,
        )
    await model.save()
    return model


async def _test_chat_model(base_url: str, api_key: str, model_name: str) -> tuple[bool, str]:
    payload = {
        "model": model_name,
        "messages": [{"role": "user", "content": "Hi"}],
        "max_tokens": 8,
        "temperature": 0,
    }
    for url in _candidate_urls(base_url, "chat/completions"):
        success, message = await _post_openai_compatible(url, api_key, payload)
        if success:
            return True, message
        if "404" not in message:
            return False, message
    return False, "Chat completions endpoint not found. Check API URL and model name."


async def _test_embedding_model(
    base_url: str,
    api_key: str,
    model_name: str,
) -> tuple[bool, str]:
    payload = {"model": model_name, "input": ["This is a test."]}
    for url in _candidate_urls(base_url, "embeddings"):
        success, message = await _post_openai_compatible(url, api_key, payload)
        if success:
            return True, message
        if "404" not in message:
            return False, message
    return False, "Embeddings endpoint not found. Check API URL and embedding model name."


async def _post_openai_compatible(
    url: str,
    api_key: str,
    payload: dict,
) -> tuple[bool, str]:
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    try:
        async with httpx.AsyncClient(timeout=20.0) as client:
            response = await client.post(url, headers=headers, json=payload)
        if response.status_code == 200:
            data = response.json()
            if "embedding" in url:
                vector = (data.get("data") or [{}])[0].get("embedding") or []
                return True, f"Embedding dimensions: {len(vector)}"
            content = (
                ((data.get("choices") or [{}])[0].get("message") or {}).get("content")
                or "(empty response)"
            )
            return True, f"Response: {str(content)[:80]}"
        if response.status_code in {401, 403}:
            return False, "Invalid API key or insufficient permissions"
        return False, f"Provider returned HTTP {response.status_code}: {response.text[:160]}"
    except httpx.TimeoutException:
        return False, "Connection timed out"
    except httpx.ConnectError:
        return False, "Cannot connect to API URL"
    except Exception as exc:
        return False, str(exc)[:200]


def _candidate_urls(base_url: str, path: str) -> list[str]:
    base = base_url.rstrip("/")
    candidates = [f"{base}/{path}"]
    if not base.endswith("/v1"):
        candidates.append(f"{base}/v1/{path}")
    return candidates
