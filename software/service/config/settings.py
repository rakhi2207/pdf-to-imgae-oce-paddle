import os
from functools import lru_cache
from typing import TypedDict

from pydantic_settings import BaseSettings, SettingsConfigDict

from config.parameter_store import get_ssm_config

ENV = os.getenv('ENV', 'dev')


class Settings(BaseSettings):
    # Core configuration from environment variables or .env file
    env: str = ENV
    app_name: str = 'python-template-api'
    app_env: str = 'development'  # different from env, used as toggle for app behavior
    log_level: str = 'INFO'
    # ignore default value for secure parameters
    bucket_name: str
    region_name: str
    redis_param: str
    db_param: str
    back_end_api_url: str
    extraction_queue: str
    completion_queue: str

    model_config = SettingsConfigDict(env_file=f'.env.{ENV}')


# Global settings instance
settings = Settings()  # pyright: ignore[reportCallIssue]


class DBConfig(TypedDict):
    host: str
    user: str
    password: str
    database: str
    port: int
    pool_size: int
    max_overflow: int
    pool_timeout: int
    pool_recycle: int


@lru_cache
def db_config():
    return get_ssm_config('db', settings.db_param, settings.region_name, DBConfig)


class RedisConfig(TypedDict):
    host: str
    port: int


@lru_cache
def redis_config():
    return get_ssm_config(
        'redis', settings.redis_param, settings.region_name, RedisConfig
    )

@lru_cache
def get_settings():
    return settings