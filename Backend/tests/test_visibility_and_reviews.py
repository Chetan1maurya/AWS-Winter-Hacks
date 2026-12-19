import json
from uuid import UUID

from app.api.dependencies import get_storage_service
from app.migrations.migrate_visibility_and_reviews import migrate_local_storage
from app.services.recipe_service import RecipeService
from app.services.storage import StorageService
from tests.conftest import FakeS3Client, auth_headers_for


def _create_recipe(client, headers, user_id, *, recipe_name="Dal Makhani", visibility="private"):
    return client.post(
        "/api/recipes",
        headers=headers,
        json={
            "recipe_name": recipe_name,
            "cook_name": "Nani",
            "language": "Hindi",
            "visibility": visibility,
            "video_s3_key": f"recordings/{user_id}/{recipe_name.lower().replace(' ', '_')}.mp4",
        },
    )


def _approve_recipe(client, repo, headers, recipe_id: str):
    service = RecipeService(repository=repo)
    service.run_processing_pipeline(UUID(recipe_id))
    res = client.post(f"/api/recipes/{recipe_id}/approve", headers=headers)
    assert res.status_code == 200
    return res.json()


def test_private_recipe_access_and_publishing_workflow(client, repo):
    user_a = auth_headers_for("user-a")
    user_b = auth_headers_for("user-b")

    # 1. User A uploads a private recipe (default)
    created = _create_recipe(client, user_a, "user-a", recipe_name="Secret Halwa")
    assert created.status_code == 201
    recipe_id = created.json()["recipe_id"]
    assert created.json()["visibility"] == "private"

    # 2. User B cannot view User A's private recipe (404)
    assert client.get(f"/api/recipes/{recipe_id}", headers=user_b).status_code == 404
    assert client.get(f"/api/recipes/{recipe_id}/playback-url", headers=user_b).status_code == 404

    # 3. User A can view their own private recipe + receive playback URL
    owner_get = client.get(f"/api/recipes/{recipe_id}", headers=user_a)
    assert owner_get.status_code == 200
    assert owner_get.json()["is_owner"] is True
    assert "https://s3.mock.local/" in owner_get.json()["playback_url"]

    # 4. User A approves and publishes their own recipe
    _approve_recipe(client, repo, user_a, recipe_id)
    # Still private -> User B still cannot view
    assert client.get(f"/api/recipes/{recipe_id}", headers=user_b).status_code == 404

    # User B cannot change User A's visibility (403)
    assert (
        client.patch(
            f"/api/recipes/{recipe_id}/visibility",
            headers=user_b,
            json={"visibility": "public"},
        ).status_code
        == 403
    )

    # User A makes it public
    pub_res = client.patch(
        f"/api/recipes/{recipe_id}/visibility",
        headers=user_a,
        json={"visibility": "public"},
    )
    assert pub_res.status_code == 200
    assert pub_res.json()["visibility"] == "public"
    assert pub_res.json()["published_at"] is not None

    # 5. User B can now view User A's public recipe and playback URL
    viewer_get = client.get(f"/api/recipes/{recipe_id}", headers=user_b)
    assert viewer_get.status_code == 200
    assert viewer_get.json()["is_owner"] is False
    assert "https://s3.mock.local/" in viewer_get.json()["playback_url"]
    assert client.get(f"/api/recipes/{recipe_id}/playback-url", headers=user_b).status_code == 200

    # 6 & 7. User B cannot edit or delete User A's public recipe
    assert (
        client.put(
            f"/api/recipes/{recipe_id}",
            headers=user_b,
            json={"recipe_name": "Stolen Halwa"},
        ).status_code
        == 403
    )
    assert client.delete(f"/api/recipes/{recipe_id}", headers=user_b).status_code == 403


def test_reviews_authorization_uniqueness_and_sanitization(client, repo):
    user_a = auth_headers_for("user-a")
    user_b = auth_headers_for("user-b")
    user_c = auth_headers_for("user-c")

    # Private recipe cannot be reviewed by User B
    priv_id = _create_recipe(client, user_a, "user-a", recipe_name="Private Chai", visibility="private").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, priv_id)
    assert (
        client.post(
            f"/api/recipes/{priv_id}/reviews",
            headers=user_b,
            json={"rating": 5, "comment": "Looks great"},
        ).status_code
        == 404
    )

    # Public approved recipe
    pub_id = _create_recipe(client, user_a, "user-a", recipe_name="Public Biryani", visibility="public").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, pub_id)

    # User A cannot review their own recipe (403)
    assert (
        client.post(
            f"/api/recipes/{pub_id}/reviews",
            headers=user_a,
            json={"rating": 5, "comment": "Best biryani"},
        ).status_code
        == 403
    )

    # User B reviews User A's public recipe (comment HTML sanitized)
    rev_res = client.post(
        f"/api/recipes/{pub_id}/reviews",
        headers=user_b,
        json={"rating": 4, "comment": "<b>Delicious</b> saffron aroma!"},
    )
    assert rev_res.status_code == 201
    review_id = rev_res.json()["id"]
    assert rev_res.json()["comment"] == "Delicious saffron aroma!"

    # Duplicate review by User B rejected (409)
    dup_res = client.post(
        f"/api/recipes/{pub_id}/reviews",
        headers=user_b,
        json={"rating": 5, "comment": "Second review"},
    )
    assert dup_res.status_code == 409

    # Neither User A (recipe owner) nor User C can edit or delete User B's review
    for bad_actor in (user_a, user_c):
        assert (
            client.put(
                f"/api/recipes/{pub_id}/reviews/{review_id}",
                headers=bad_actor,
                json={"rating": 1},
            ).status_code
            == 403
        )
        assert (
            client.delete(
                f"/api/recipes/{pub_id}/reviews/{review_id}",
                headers=bad_actor,
            ).status_code
            == 403
        )

    # User B updates own review -> rating aggregate updates
    upd_res = client.put(
        f"/api/recipes/{pub_id}/reviews/{review_id}",
        headers=user_b,
        json={"rating": 5, "comment": "Even better on day two!"},
    )
    assert upd_res.status_code == 200
    list_rev = client.get(f"/api/recipes/{pub_id}/reviews", headers=user_c).json()
    assert list_rev["average_rating"] == 5.0
    assert list_rev["review_count"] == 1


def test_public_discovery_pagination_and_no_private_leaks(client, repo):
    user_a = auth_headers_for("user-a")
    user_b = auth_headers_for("user-b")

    # 1 private approved, 1 public unapproved, 2 public approved
    priv_id = _create_recipe(client, user_a, "user-a", recipe_name="Secret Poha", visibility="private").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, priv_id)

    _create_recipe(client, user_a, "user-a", recipe_name="Draft Public Poha", visibility="public")

    pub1_id = _create_recipe(client, user_a, "user-a", recipe_name="Public Poha One", visibility="public").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, pub1_id)

    pub2_id = _create_recipe(client, user_a, "user-a", recipe_name="Public Poha Two", visibility="public").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, pub2_id)

    # Search for "Poha" in public discovery must return ONLY the 2 approved public recipes
    page1 = client.get("/api/recipes/public", headers=user_b, params={"search": "Poha", "limit": 1, "offset": 0})
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 2
    assert len(body1["recipes"]) == 1
    assert body1["next_offset"] == 1

    page2 = client.get("/api/recipes/public", headers=user_b, params={"search": "Poha", "limit": 1, "offset": 1})
    assert page2.status_code == 200
    assert len(page2.json()["recipes"]) == 1
    assert page2.json()["next_offset"] is None


def test_delete_cleans_up_s3_and_reviews_and_handles_s3_failure(client, repo, test_settings, fake_s3):
    user_a = auth_headers_for("user-a")
    user_b = auth_headers_for("user-b")

    pub_id = _create_recipe(client, user_a, "user-a", recipe_name="Delete Me", visibility="public").json()["recipe_id"]
    _approve_recipe(client, repo, user_a, pub_id)
    client.post(
        f"/api/recipes/{pub_id}/reviews",
        headers=user_b,
        json={"rating": 4, "comment": "Nice"},
    )

    # If S3 delete fails, recipe must NOT be deleted from DB
    client.app.dependency_overrides[get_storage_service] = lambda: StorageService(
        settings=test_settings,
        s3_client=FakeS3Client(should_fail=True),
    )
    fail_del = client.delete(f"/api/recipes/{pub_id}", headers=user_a)
    assert fail_del.status_code == 502
    assert client.get(f"/api/recipes/{pub_id}", headers=user_a).status_code == 200

    # Restore working S3 -> delete succeeds and removes S3 object + recipe + reviews
    client.app.dependency_overrides[get_storage_service] = lambda: StorageService(
        settings=test_settings,
        s3_client=fake_s3,
    )
    ok_del = client.delete(f"/api/recipes/{pub_id}", headers=user_a)
    assert ok_del.status_code == 204
    assert any(c["method"] == "delete_object" for c in fake_s3.calls)
    assert client.get(f"/api/recipes/{pub_id}", headers=user_a).status_code == 404


def test_migration_sets_private_default_without_losing_data(tmp_path):
    recipes_file = tmp_path / "recipes.json"
    reviews_file = tmp_path / "reviews.json"
    legacy_record = {
        "recipe_id": "11111111-1111-1111-1111-111111111111",
        "user_id": "legacy-user",
        "recipe_name": "Legacy Khichdi",
        "cook_name": "Dadi",
        "language": "Hindi",
        "video_s3_key": "recordings/legacy-user/khichdi.mp4",
        "ingredients": [{"name": "Moong Dal", "quantity": "1 cup", "notes": ""}],
        "status": "approved",
    }
    recipes_file.write_text(json.dumps([legacy_record]), encoding="utf-8")

    summary = migrate_local_storage(str(recipes_file), str(reviews_file))
    assert summary == {"total_recipes": 1, "migrated_recipes": 1}

    migrated = json.loads(recipes_file.read_text(encoding="utf-8"))
    assert migrated[0]["visibility"] == "private"
    assert migrated[0]["ingredients"][0]["name"] == "Moong Dal"
    assert reviews_file.exists()
