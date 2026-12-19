from uuid import UUID

from app.api.dependencies import get_storage_service
from app.models.recipe import RECIPE_NAME_MAX_LENGTH
from app.services.recipe_service import RecipeService
from app.services.storage import StorageService
from tests.conftest import FakeS3Client, auth_headers_for


def _create_recipe(client, headers, user_id="owner-1", recipe_name="Kheer"):
    return client.post(
        "/api/recipes",
        headers=headers,
        json={
            "recipe_name": recipe_name,
            "cook_name": "Dadi",
            "language": "Hindi",
            "video_s3_key": f"recordings/{user_id}/kheer.mp4",
        },
    )


def test_requires_authentication_for_recipe_endpoints(client):
    sample_id = "11111111-1111-1111-1111-111111111111"
    review_id = "22222222-2222-2222-2222-222222222222"

    assert client.get("/api/auth/me").status_code == 401
    assert client.post("/api/recipes/upload-url", json={}).status_code == 401
    assert client.post("/api/recipes", json={}).status_code == 401
    assert client.get("/api/recipes").status_code == 401
    assert client.get("/api/recipes/public").status_code == 401
    assert client.get(f"/api/recipes/{sample_id}").status_code == 401
    assert client.get(f"/api/recipes/{sample_id}/status").status_code == 401
    assert client.get(f"/api/recipes/{sample_id}/playback-url").status_code == 401
    assert client.put(f"/api/recipes/{sample_id}", json={}).status_code == 401
    assert client.patch(f"/api/recipes/{sample_id}/visibility", json={"visibility": "public"}).status_code == 401
    assert client.post(f"/api/recipes/{sample_id}/approve").status_code == 401
    assert client.delete(f"/api/recipes/{sample_id}").status_code == 401
    assert client.get(f"/api/recipes/{sample_id}/reviews").status_code == 401
    assert client.post(f"/api/recipes/{sample_id}/reviews", json={"rating": 5, "comment": "hi"}).status_code == 401
    assert client.put(f"/api/recipes/{sample_id}/reviews/{review_id}", json={"rating": 5}).status_code == 401
    assert client.delete(f"/api/recipes/{sample_id}/reviews/{review_id}").status_code == 401


def test_rejects_expired_and_tampered_tokens(client):
    res_exp = client.get(
        "/api/recipes",
        headers={"Authorization": "Bearer expired-token"},
    )
    assert res_exp.status_code == 401

    res_sig = client.get(
        "/api/recipes",
        headers={"Authorization": "Bearer invalid-tampered-token"},
    )
    assert res_sig.status_code == 401


def test_enforces_ownership_on_read_status_update_approve_and_delete(client, repo):
    owner_headers = auth_headers_for("owner-1")
    other_headers = auth_headers_for("attacker-2")

    created = _create_recipe(client, owner_headers, user_id="owner-1").json()
    recipe_id = created["recipe_id"]

    # Attacker cannot read private recipe (404 to hide existence) and gets 403 on mutations
    assert client.get(f"/api/recipes/{recipe_id}", headers=other_headers).status_code == 404
    assert client.get(f"/api/recipes/{recipe_id}/status", headers=other_headers).status_code == 403
    assert (
        client.put(
            f"/api/recipes/{recipe_id}",
            headers=other_headers,
            json={"recipe_name": "Hacked"},
        ).status_code
        == 403
    )
    assert (
        client.post(f"/api/recipes/{recipe_id}/approve", headers=other_headers).status_code
        == 403
    )
    assert client.delete(f"/api/recipes/{recipe_id}", headers=other_headers).status_code == 403

    # Owner cannot supply someone else's S3 key prefix
    bad_key = _create_recipe(client, owner_headers, user_id="attacker-2")
    assert bad_key.status_code == 422


def test_update_cannot_change_status_and_controlled_approval_works(client, repo):
    owner_headers = auth_headers_for("owner-1")
    created = _create_recipe(client, owner_headers, user_id="owner-1").json()
    recipe_id = created["recipe_id"]

    # Attempting to pass status in PUT body must not change status
    put_res = client.put(
        f"/api/recipes/{recipe_id}",
        headers=owner_headers,
        json={"recipe_name": "Updated Kheer", "status": "approved"},
    )
    assert put_res.status_code == 200
    assert put_res.json()["status"] == "uploaded"

    # Approval before 'review' status must fail with 409
    premature_approve = client.post(
        f"/api/recipes/{recipe_id}/approve",
        headers=owner_headers,
    )
    assert premature_approve.status_code == 409
    assert premature_approve.json()["error"]["code"] == "invalid_status_transition"

    # Advance to 'review' via backend pipeline, then approve
    service = RecipeService(repository=repo)
    service.run_processing_pipeline(UUID(recipe_id))

    approve_res = client.post(
        f"/api/recipes/{recipe_id}/approve",
        headers=owner_headers,
    )
    assert approve_res.status_code == 200
    assert approve_res.json()["status"] == "approved"


def test_s3_object_content_validation_blocks_spoofed_upload_on_create(
    client, test_settings
):
    owner_headers = auth_headers_for("owner-1")
    client.app.dependency_overrides[get_storage_service] = lambda: StorageService(
        settings=test_settings,
        s3_client=FakeS3Client(stored_bytes=b"MZ\x90\x00not-a-video", stored_size=1024),
    )

    res = _create_recipe(client, owner_headers, user_id="owner-1")
    assert res.status_code == 422
    assert res.json()["error"]["code"] == "invalid_file"


def test_recipe_name_validation_consistent_on_create_and_update(client):
    owner_headers = auth_headers_for("owner-1")

    # Empty / whitespace-only rejected on create
    for bad_name in ("", "   ", "\t\n"):
        res = _create_recipe(client, owner_headers, user_id="owner-1", recipe_name=bad_name)
        assert res.status_code == 422

    # Too-long name rejected on create
    too_long = "A" * (RECIPE_NAME_MAX_LENGTH + 1)
    assert _create_recipe(client, owner_headers, user_id="owner-1", recipe_name=too_long).status_code == 422

    # Create valid recipe, then verify same rules on update
    created = _create_recipe(client, owner_headers, user_id="owner-1", recipe_name="  Gajar Halwa  ").json()
    assert created["recipe_name"] == "Gajar Halwa"
    recipe_id = created["recipe_id"]

    for bad_name in ("", "   ", too_long):
        res = client.put(
            f"/api/recipes/{recipe_id}",
            headers=owner_headers,
            json={"recipe_name": bad_name},
        )
        assert res.status_code == 422
