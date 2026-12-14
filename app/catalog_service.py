from .catalog import internal_router, router
from .config import DatabaseSettings
from .service import create_service

app = create_service("Контентика · каталог", DatabaseSettings(), router, internal_router)
