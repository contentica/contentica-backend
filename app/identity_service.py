from .auth import router
from .config import IdentitySettings
from .service import create_service

app = create_service("Контентика · авторизация", IdentitySettings(), router)
