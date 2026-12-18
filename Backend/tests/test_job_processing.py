from uuid import UUID

import pytest

from app.core.exceptions import InvalidStatusTransitionError
from app.models.recipe import RecipeStatus
from app.services.recipe_service import RecipeService


def test_job_status_polling_and_stage_progression(client, repo, auth_headers):
    create_res = client.post(
        "/api/recipes",
        headers=auth_headers,
        json={
            "recipe_name": "Saffron Biryani",
            "cook_name": "Zainab Begum",
            "language": "Hindi",
            "video_s3_key": "recordings/fam-1/biryani.mp4",
        },
    )
    assert create_res.status_code == 201
    recipe_id = UUID(create_res.json()["recipe_id"])

    # Initial status must be uploaded (never prematurely completed)
    status_res = client.get(f"/api/recipes/{recipe_id}/status", headers=auth_headers)
    assert status_res.status_code == 200
    assert status_res.json()["status"] == "uploaded"
    assert status_res.json()["progress"] == 15

    # Run sequential pipeline via service layer
    service = RecipeService(repository=repo)
    seen_statuses: list[str] = []

    def record_stage(rec):
        seen_statuses.append(str(rec.status))

    service.run_processing_pipeline(
        recipe_id,
        stage_hooks={
            RecipeStatus.TRANSCRIBING: record_stage,
            RecipeStatus.ANALYZING: record_stage,
            RecipeStatus.GENERATING: record_stage,
            RecipeStatus.REVIEW: record_stage,
        },
    )

    assert seen_statuses == ["transcribing", "analyzing", "generating", "review"]

    final_status = client.get(f"/api/recipes/{recipe_id}/status", headers=auth_headers)
    assert final_status.status_code == 200
    assert final_status.json()["status"] == "review"
    assert final_status.json()["progress"] == 100


def test_failed_job_stores_error_message_and_never_completes(client, repo, auth_headers):
    create_res = client.post(
        "/api/recipes",
        headers=auth_headers,
        json={
            "recipe_name": "Aloo Paratha",
            "cook_name": "Dadi",
            "language": "Automatic",
            "video_s3_key": "recordings/fam-1/paratha.mp4",
        },
    )
    recipe_id = UUID(create_res.json()["recipe_id"])
    service = RecipeService(repository=repo)

    def failing_hook(_rec):
        raise RuntimeError("Audio stream corrupted during transcription")

    with pytest.raises(RuntimeError):
        service.run_processing_pipeline(
            recipe_id,
            stage_hooks={RecipeStatus.TRANSCRIBING: failing_hook},
        )

    status_res = client.get(f"/api/recipes/{recipe_id}/status", headers=auth_headers)
    assert status_res.status_code == 200
    body = status_res.json()
    assert body["status"] == "failed"
    assert body["progress"] == 0
    assert body["error_message"] == "Audio stream corrupted during transcription"
    assert body["message"] == "Audio stream corrupted during transcription"


def test_invalid_status_transition_rejected(client, repo, auth_headers):
    create_res = client.post(
        "/api/recipes",
        headers=auth_headers,
        json={
            "recipe_name": "Chai",
            "cook_name": "Papa",
            "language": "English",
            "video_s3_key": "recordings/fam-1/chai.mp4",
        },
    )
    recipe_id = UUID(create_res.json()["recipe_id"])
    service = RecipeService(repository=repo)

    with pytest.raises(InvalidStatusTransitionError):
        service.advance_status(recipe_id, RecipeStatus.APPROVED)
