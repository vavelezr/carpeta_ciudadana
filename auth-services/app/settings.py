from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    OPERATOR_ID: str = "OP_A"
    JWT_ALG: str = "HS256"          # si luego usan JWKS, cambian a RS256
    JWT_SECRET: str = "super_secret_compartido"  # igual en transfer-service
    TOKEN_EXP_SECS: int = 900

settings = Settings()
