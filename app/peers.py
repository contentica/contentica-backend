from typing import Annotated

import httpx
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from pydantic import TypeAdapter, ValidationError

from .config import LearningSettings
from .schemas import MaterialOut, ProgramDetail, UserOut

material_list = TypeAdapter(list[MaterialOut])
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


class Peers:
    def __init__(self, http: httpx.Client, settings: LearningSettings):
        self.http = http
        self.identity = httpx.URL(str(settings.identity_url))
        self.catalog = httpx.URL(str(settings.catalog_url))

    def account(self, token: str) -> UserOut:
        try:
            response = self.http.get(
                self.identity.join("/users/me"),
                headers={"Authorization": f"Bearer {token}"},
            )
        except httpx.RequestError:
            raise HTTPException(503, "Сервис авторизации недоступен") from None
        if response.status_code == 401:
            raise HTTPException(401, "Неверный или просроченный токен", {"WWW-Authenticate": "Bearer"})
        if response.status_code != 200:
            raise HTTPException(503, "Сервис авторизации недоступен")
        try:
            return UserOut.model_validate_json(response.content)
        except ValidationError:
            raise HTTPException(502, "Некорректный ответ сервиса авторизации") from None

    def program(self, program_id: int) -> ProgramDetail:
        try:
            response = self.http.get(self.catalog.join(f"/programs/{program_id}"))
        except httpx.RequestError:
            raise HTTPException(503, "Сервис каталога недоступен") from None
        if response.status_code == 404:
            raise HTTPException(404, "Программа не найдена")
        if response.status_code != 200:
            raise HTTPException(503, "Сервис каталога недоступен")
        try:
            return ProgramDetail.model_validate_json(response.content)
        except ValidationError:
            raise HTTPException(502, "Некорректный ответ сервиса каталога") from None

    def materials(self, ids: list[int]) -> dict[int, MaterialOut]:
        if not ids:
            return {}
        try:
            response = self.http.post(self.catalog.join("/internal/materials"), json={"ids": ids})
        except httpx.RequestError:
            raise HTTPException(503, "Сервис каталога недоступен") from None
        if response.status_code != 200:
            raise HTTPException(503, "Сервис каталога недоступен")
        try:
            return {item.id: item for item in material_list.validate_json(response.content)}
        except ValidationError:
            raise HTTPException(502, "Некорректный ответ сервиса каталога") from None

    def ordered_materials(self, ids: list[int]) -> list[MaterialOut]:
        materials = self.materials(ids)
        if any(material_id not in materials for material_id in ids):
            raise HTTPException(502, "Каталог не вернул сохранённый материал")
        return [materials[material_id] for material_id in ids]


def get_peers(request: Request) -> Peers:
    return request.app.state.peers


PeerServices = Annotated[Peers, Depends(get_peers)]


def current_account(token: Annotated[str, Depends(oauth2_scheme)], peers: PeerServices) -> UserOut:
    return peers.account(token)


CurrentAccount = Annotated[UserOut, Depends(current_account)]
