from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    llm_api_key: str = ""
    llm_base_url: str = "https://api.deepseek.com/v1"
    llm_model: str = "deepseek-chat"
    embedding_model: str = "BAAI/bge-small-zh-v1.5"
    embedding_backend: str = "tfidf"  # "tfidf" 默认零下载；"embed" 切到 sentence-transformers
    data_dir: str = "./data"
    store_dir: str = "./data/store"
    chunk_size: int = 500
    chunk_overlap: int = 50
    top_k: int = 5
    log_level: str = "INFO"


settings = Settings()
