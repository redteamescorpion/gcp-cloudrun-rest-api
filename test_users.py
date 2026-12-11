USER = {
    "username": "juan.delgado",
    "email": "juan.delgado@example.com",
    "first_name": "Juan",
    "last_name": "Delgado",
    "role": "admin",
    "active": True,
}

def test_create_user_returns_complete_resource(client):
    response = client.post("/api/v1/users", json=USER)
    assert response.status_code == 201
    body = response.json()
    assert body["username"] == USER["username"]
    assert body["role"] == "admin"
    assert body["id"] == 1
    assert "created_at" in body and "updated_at" in body

def test_list_get_update_delete_user_lifecycle(client):
    created = client.post("/api/v1/users", json=USER).json()
    user_id = created["id"]
    assert client.get("/api/v1/users").status_code == 200
    assert client.get(f"/api/v1/users/{user_id}").json()["email"] == USER["email"]
    updated = client.patch(f"/api/v1/users/{user_id}", json={"active": False, "first_name": "Juan Alberto"})
    assert updated.status_code == 200
    assert updated.json()["active"] is False
    assert updated.json()["first_name"] == "Juan Alberto"
    assert client.delete(f"/api/v1/users/{user_id}").status_code == 204
    assert client.get(f"/api/v1/users/{user_id}").status_code == 404

def test_duplicate_username_or_email_returns_conflict(client):
    assert client.post("/api/v1/users", json=USER).status_code == 201
    duplicate = {**USER, "email": "another@example.com"}
    assert client.post("/api/v1/users", json=duplicate).status_code == 409

def test_invalid_email_and_role_are_rejected(client):
    invalid = {**USER, "email": "not-an-email"}
    assert client.post("/api/v1/users", json=invalid).status_code == 422
    invalid_role = {**USER, "username": "other.user", "email": "other@example.com", "role": "superuser"}
    assert client.post("/api/v1/users", json=invalid_role).status_code == 422

def test_missing_user_returns_404(client):
    assert client.get("/api/v1/users/999").status_code == 404
    assert client.patch("/api/v1/users/999", json={"active": False}).status_code == 404
    assert client.delete("/api/v1/users/999").status_code == 404

def test_pagination_and_active_filter(client):
    client.post("/api/v1/users", json=USER)
    second = {**USER, "username": "guest.user", "email": "guest@example.com", "role": "guest", "active": False}
    client.post("/api/v1/users", json=second)
    assert len(client.get("/api/v1/users?limit=1").json()) == 1
    assert len(client.get("/api/v1/users?active=false").json()) == 1
