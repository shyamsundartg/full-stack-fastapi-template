import uuid

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.core.config import settings
from tests.utils.item import create_random_item
from tests.utils.utils import random_lower_string


def _create_tag(client: TestClient, headers: dict[str, str], name: str) -> dict:
    response = client.post(
        f"{settings.API_V1_STR}/tags/", headers=headers, json={"name": name}
    )
    assert response.status_code == 200
    return response.json()


def test_create_and_read_tags(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    name = random_lower_string()[:20]
    tag = _create_tag(client, normal_user_token_headers, name)
    assert tag["name"] == name
    response = client.get(
        f"{settings.API_V1_STR}/tags/", headers=normal_user_token_headers
    )
    assert response.status_code == 200
    assert name in [t["name"] for t in response.json()["data"]]


def test_create_tag_twice(
    client: TestClient, normal_user_token_headers: dict[str, str]
) -> None:
    name = random_lower_string()[:20]
    _create_tag(client, normal_user_token_headers, name)
    response = client.post(
        f"{settings.API_V1_STR}/tags/",
        headers=normal_user_token_headers,
        json={"name": name},
    )
    assert response.status_code == 409


def test_set_item_tags(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    item = client.post(
        f"{settings.API_V1_STR}/items/",
        headers=superuser_token_headers,
        json={"title": "Tagged item"},
    ).json()
    tag = _create_tag(client, superuser_token_headers, random_lower_string()[:20])
    response = client.put(
        f"{settings.API_V1_STR}/items/{item['id']}/tags",
        headers=superuser_token_headers,
        json={"tag_ids": [tag["id"]]},
    )
    assert response.status_code == 200
    assert [t["id"] for t in response.json()["tags"]] == [tag["id"]]

    response = client.put(
        f"{settings.API_V1_STR}/items/{item['id']}/tags",
        headers=superuser_token_headers,
        json={"tag_ids": []},
    )
    assert response.status_code == 200
    assert response.json()["tags"] == []


def test_set_item_tags_not_owner(
    client: TestClient, normal_user_token_headers: dict[str, str], db: Session
) -> None:
    item = create_random_item(db)
    response = client.put(
        f"{settings.API_V1_STR}/items/{item.id}/tags",
        headers=normal_user_token_headers,
        json={"tag_ids": []},
    )
    assert response.status_code == 403


def test_set_item_tags_unknown_tag(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    item = client.post(
        f"{settings.API_V1_STR}/items/",
        headers=superuser_token_headers,
        json={"title": "Item"},
    ).json()
    response = client.put(
        f"{settings.API_V1_STR}/items/{item['id']}/tags",
        headers=superuser_token_headers,
        json={"tag_ids": [str(uuid.uuid4())]},
    )
    assert response.status_code == 404


def test_delete_tag_keeps_item(
    client: TestClient, superuser_token_headers: dict[str, str]
) -> None:
    item = client.post(
        f"{settings.API_V1_STR}/items/",
        headers=superuser_token_headers,
        json={"title": "Item"},
    ).json()
    tag = _create_tag(client, superuser_token_headers, random_lower_string()[:20])
    client.put(
        f"{settings.API_V1_STR}/items/{item['id']}/tags",
        headers=superuser_token_headers,
        json={"tag_ids": [tag["id"]]},
    )
    response = client.delete(
        f"{settings.API_V1_STR}/tags/{tag['id']}", headers=superuser_token_headers
    )
    assert response.status_code == 200
    response = client.get(
        f"{settings.API_V1_STR}/items/{item['id']}", headers=superuser_token_headers
    )
    assert response.status_code == 200
    assert response.json()["tags"] == []
