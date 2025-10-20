from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    OPERATOR_ID: str = "OP_A"
    JWT_ALG: str = "HS256"
    JWT_SECRET: str = "super_secret_compartido"  # MISMO valor que en auth-service
    DATABASE_URL: str = "sqlite:///./data.db"
    TRANSFER_RECEIVE_SCOPE: str = "transfer:receive"
    TRANSFER_CONFIRM_SCOPE: str = "transfer:confirm"
    ORCHESTRATOR_BASE_URL: str = "https://govcarpeta-apis-4905ff3c005b.herokuapp.com"
    CITIZEN_JWT_SECRET: str = "demo_citizen_secret"
    CITIZEN_JWT_ALG: str = "HS256"
    CITIZEN_TOKEN_EXP_SECS: int = 3600
settings = Settings()
