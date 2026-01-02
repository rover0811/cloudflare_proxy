from abc import ABC, abstractmethod
from fastapi import Request

from .config import Config


class Authenticator(ABC):
    @abstractmethod
    def validate(self, request: Request) -> bool:
        """
        X-Proxy-Key 헤더 검증

        Returns:
            True if valid, False otherwise
        """
        pass


class HeaderAuthenticator(Authenticator):
    """X-Proxy-Key 헤더 기반 인증"""

    def __init__(self, config: Config):
        self.config = config

    def validate(self, request: Request) -> bool:
        key = request.headers.get("X-Proxy-Key")
        return key == self.config.proxy_secret