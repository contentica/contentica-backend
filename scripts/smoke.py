"""Verify the frontend API contract against a running stack with demo data."""

import argparse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess
from uuid import uuid4

import httpx


def expect(response: httpx.Response, status: int):
    if response.status_code != status:
        raise AssertionError(
            f"{response.request.method} {response.request.url.path}: "
            f"expected {status}, got {response.status_code}: {response.text}"
        )
    return response.json() if response.content else None


def account(client: httpx.Client) -> dict[str, str]:
    email = f"smoke-{uuid4().hex}@example.com"
    password = uuid4().hex
    data = {"email": email, "username": "Smoke test", "password": password}
    expect(client.post("/auth/register", json=data), 201)
    expect(client.post("/auth/register", json=data), 400)
    expect(client.post("/auth/login", data={"username": email, "password": "wrong"}), 401)
    token = expect(client.post("/auth/login", data={"username": email, "password": password}), 200)
    return {"Authorization": f"Bearer {token['access_token']}"}


def check(base_url: str, recreate: bool) -> None:
    with httpx.Client(base_url=base_url, timeout=15, trust_env=False) as client:
        health = expect(client.get("/health"), 200)
        assert health["services"] == {key: "ok" for key in ("identity", "catalog", "learning")}
        paths = expect(client.get("/openapi.json"), 200)["paths"]
        assert "/collections" in paths and "/activity" in paths and "/internal/materials" not in paths
        expect(client.post("/internal/materials", json={"ids": [1]}), 404)
        assert expect(client.get("/materials", params={"q": "postgresql", "format": "book"}), 200)["total"] >= 1
        program = expect(client.get("/programs", params={"direction": "frontend"}), 200)[0]
        items = expect(client.get(f"/programs/{program['id']}"), 200)["items"]
        first, second = [item["material"]["id"] for item in items[:2]]

        owner = account(client)
        other = account(client)
        profile = expect(client.get("/users/me", headers=owner), 200)
        expect(client.get("/favorites"), 401)
        for _ in range(2):
            expect(client.put(f"/favorites/{first}", headers=owner), 204)

        collection = expect(client.post("/collections", json={"title": "Saved"}, headers=owner), 201)
        collection_path = f"/collections/{collection['id']}"
        expect(client.get(collection_path, headers=other), 404)
        for _ in range(2):
            expect(client.put(f"{collection_path}/items/{first}", headers=owner), 204)

        trajectory = expect(client.post("/trajectories", json={"title": "Plan"}, headers=owner), 201)
        path = f"/trajectories/{trajectory['id']}"
        expect(client.get(path, headers=other), 404)
        for material_id in (first, second, first):
            expect(client.put(f"{path}/items/{material_id}", headers=owner), 200)
        ordered = expect(client.put(f"{path}/items/order", json={"material_ids": [second, first]}, headers=owner), 200)
        assert [item["material"]["id"] for item in ordered["items"]] == [second, first]
        for _ in range(2):
            progress = expect(client.put(
                f"{path}/items/{first}/completion", json={"completed": True}, headers=owner,
            ), 200)
            assert progress["progress_percent"] == 50
        history = expect(client.get("/activity", headers=owner), 200)
        assert [entry["kind"] for entry in history["items"]] == [
            "material_completed", "trajectory_created", "collection_material_added",
            "collection_created", "favorite_added",
        ]
        assert expect(client.get("/activity", headers=other), 200)["total"] == 0

    if recreate:
        root = Path(__file__).resolve().parents[1]
        subprocess.run(["docker", "compose", "down"], cwd=root, check=True)
        subprocess.run(
            ["docker", "compose", "up", "--wait", "--wait-timeout", "180", "--no-build"], cwd=root, check=True,
        )

    with httpx.Client(base_url=base_url, timeout=15, trust_env=False) as client:
        assert expect(client.get("/users/me", headers=owner), 200) == profile
        assert expect(client.get(path, headers=owner), 200)["progress_percent"] == 50
        assert expect(client.get("/favorites", headers=owner), 200)["total"] == 1
        assert expect(client.get(f"{collection_path}/items", headers=owner), 200)["total"] == 1
        assert expect(client.get("/activity", headers=owner), 200)["total"] == 5

        # A concurrent double click must create exactly one private copy.
        enroll = f"/trajectories/programs/{program['id']}"
        expect(client.put(enroll), 401)
        expect(client.put("/trajectories/programs/2147483647", headers=owner), 404)
        with ThreadPoolExecutor(max_workers=2) as pool:
            copies = list(pool.map(lambda _: expect(client.put(enroll, headers=owner), 200), range(2)))
        assert copies[0]["id"] == copies[1]["id"]
        assert [i["material"]["id"] for i in copies[0]["items"]] == [i["material"]["id"] for i in items]
        assert expect(client.get("/trajectories/programs", headers=other), 200) == {}
        copy_path = f"/trajectories/{copies[0]['id']}"
        expect(client.put(copy_path, json={"title": "Private copy", "description": "Edited"}, headers=owner), 200)
        expect(client.put(f"{copy_path}/items/{first}/completion", json={"completed": True}, headers=owner), 200)
        repeated = expect(client.put(enroll, headers=owner), 200)
        assert repeated["title"] == "Private copy" and repeated["completed_items"] == 1
        assert expect(client.get(f"/programs/{program['id']}"), 200)["title"] == program["title"]
        expect(client.delete(copy_path, headers=other), 404)
        reduced = expect(client.delete(f"{copy_path}/items/{second}", headers=owner), 200)
        assert reduced["total_items"] == len(items) - 1 and reduced["completed_items"] == 1
        expect(client.delete(copy_path, headers=owner), 204)
        assert expect(client.get("/trajectories/programs", headers=owner), 200) == {}
        matches = expect(client.get("/materials", params={
            "q": "USEEFFECT", "format": "article", "direction": "frontend", "level": "advanced",
        }), 200)
        assert any("useeffect" in m["tags"] for m in matches["items"])
        assert expect(client.get("/materials", params={"q": "ДИЗАЙН"}), 200)["total"] >= 1

    print("Smoke test passed (auth, catalog, favorites, collections, progress, activity, program import).")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8000")
    parser.add_argument("--recreate", action="store_true", help="recreate this Compose stack and check persistence")
    args = parser.parse_args()
    check(args.url, args.recreate)
