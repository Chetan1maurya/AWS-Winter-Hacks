from uuid import UUID, uuid4

from tests.conftest import auth_headers_for


def _create_sample_recipe(
    client,
    headers,
    *,
    recipe_name="Nani's Dal Makhani",
    language="Hindi",
    user_prefix="fam-1",
):
    return client.post(
        "/api/recipes",
        headers=headers,
        json={
            "recipe_name": recipe_name,
            "cook_name": "Harpreet Kaur",
            "language": language,
            "video_s3_key": f"recordings/{user_prefix}/dal.mp4",
        },
    )


def test_create_recipe_returns_uuid_and_uploaded_status(client, auth_headers):
    response = _create_sample_recipe(client, auth_headers)
    assert response.status_code == 201
    body = response.json()
    UUID(body["recipe_id"])
    assert body["user_id"] == "fam-1"
    assert body["status"] == "uploaded"
    assert body["recipe_name"] == "Nani's Dal Makhani"
    assert body["cook_name"] == "Harpreet Kaur"
    assert body["ingredients"] == []
    assert body["steps"] == []


def test_get_recipe_and_not_found(client, auth_headers):
    created = _create_sample_recipe(client, auth_headers).json()
    recipe_id = created["recipe_id"]

    res = client.get(f"/api/recipes/{recipe_id}", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["recipe_id"] == recipe_id

    missing = client.get(f"/api/recipes/{uuid4()}", headers=auth_headers)
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "recipe_not_found"


def test_update_recipe_fields_and_name_validation(client, auth_headers):
    created = _create_sample_recipe(
        client, auth_headers, recipe_name="  Nani's Dal Makhani  "
    ).json()
    assert created["recipe_name"] == "Nani's Dal Makhani"
    recipe_id = created["recipe_id"]

    update_res = client.put(
        f"/api/recipes/{recipe_id}",
        headers=auth_headers,
        json={
            "recipe_name": "  Amritsari Dal Makhani  ",
            "ingredients": [
                {"name": "Black Urad Dal", "quantity": "1 cup", "notes": "Soaked overnight"}
            ],
            "steps": [
                {
                    "step_number": 1,
                    "title": "Simmer dal",
                    "description": "Cook gently on low flame.",
                    "timestamp": "01:12",
                    "visual_cue": "Dal skins split softly.",
                }
            ],
            "traditional_tips": ["Never rush dal on high heat."],
            "visual_cues": [{"timestamp": "01:12", "cue": "Creamy texture"}],
            "missing_information": ["Salt added andaaz se at 02:10"],
        },
    )
    assert update_res.status_code == 200
    body = update_res.json()
    assert body["recipe_name"] == "Amritsari Dal Makhani"
    assert len(body["ingredients"]) == 1
    assert body["ingredients"][0]["name"] == "Black Urad Dal"
    assert body["steps"][0]["timestamp"] == "01:12"
    assert body["traditional_tips"] == ["Never rush dal on high heat."]
    assert body["missing_information"] == ["Salt added andaaz se at 02:10"]


def test_list_recipes_with_filters_scoped_to_authenticated_user(client):
    u1_headers = auth_headers_for("u1")
    u2_headers = auth_headers_for("u2")

    _create_sample_recipe(client, u1_headers, recipe_name="Dal Makhani", language="Hindi", user_prefix="u1")
    _create_sample_recipe(client, u1_headers, recipe_name="Masala Dosa", language="English", user_prefix="u1")
    _create_sample_recipe(client, u2_headers, recipe_name="Poha", language="Hindi", user_prefix="u2")

    u1_all = client.get("/api/recipes", headers=u1_headers)
    assert u1_all.status_code == 200
    assert u1_all.json()["total"] == 2

    u1_hindi = client.get("/api/recipes", headers=u1_headers, params={"language": "Hindi"})
    assert u1_hindi.status_code == 200
    assert u1_hindi.json()["total"] == 1
    assert u1_hindi.json()["recipes"][0]["recipe_name"] == "Dal Makhani"

    u1_search = client.get("/api/recipes", headers=u1_headers, params={"search": "dosa"})
    assert u1_search.status_code == 200
    assert u1_search.json()["total"] == 1
    assert u1_search.json()["recipes"][0]["recipe_name"] == "Masala Dosa"

    u2_all = client.get("/api/recipes", headers=u2_headers)
    assert u2_all.status_code == 200
    assert u2_all.json()["total"] == 1
    assert u2_all.json()["recipes"][0]["recipe_name"] == "Poha"


def test_delete_recipe(client, auth_headers):
    created = _create_sample_recipe(client, auth_headers).json()
    recipe_id = created["recipe_id"]

    del_res = client.delete(f"/api/recipes/{recipe_id}", headers=auth_headers)
    assert del_res.status_code == 204

    get_res = client.get(f"/api/recipes/{recipe_id}", headers=auth_headers)
    assert get_res.status_code == 404
