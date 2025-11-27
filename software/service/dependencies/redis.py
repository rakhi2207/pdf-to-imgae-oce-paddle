from collections.abc import Awaitable

from redis import Redis
from redlock import Lock, Redlock

from config.settings import redis_config
from dependencies.memstore import MemoryStore

def get_redis_client():
    cfg = redis_config()
    redis_client = Redis(host=cfg['host'], port=cfg['port'], db=0, ssl=True, decode_responses=True)
    redlock = Redlock([redis_client])
    return redis_client, redlock


class RedisService(MemoryStore):
    client: Redis
    redlock: Redlock

    def __init__(self):
        self.client, self.redlock = get_redis_client()

    def get_key(self, key: str):
        value = self.client.get(key)
        assert not isinstance(value, Awaitable)
        return value

    def set_key(self, key: str, value: str | bool | int | float, ex: int | None = None):
        self.client.set(key, value, ex=ex)

    def delete_key(self, key: str):
        self.client.delete(key)

    def acquire_lock(self, lock_key: str, ttl: int | None = None):
        return self.redlock.lock(lock_key, ttl)

    def release_lock(self, lock: Lock):
        return self.redlock.unlock(lock)

    def add_to_set(self, set_key: str, value: str | int | float | bool) -> None:
        self.client.sadd(set_key, value)

    def remove_from_set(self, set_key: str, value: str | int | float | bool) -> None:
        self.client.srem(set_key, value)

    def is_member_of_set(self, set_key: str, value: str) -> bool:
        result = self.client.sismember(set_key, value)
        assert not isinstance(result, Awaitable)
        return result == 1

    def get_set_members(self, set_key: str) -> set[str | int | float | bool] | None:
        values = self.client.smembers(set_key)
        assert not isinstance(values, Awaitable)
        return values

    def add_to_map(
        self, map_key: str, field: str, value: str | int | float | bool
    ) -> None:
        self.client.hset(map_key, mapping={field: value})

    def remove_from_map(self, map_key: str, field: str) -> None:
        self.client.hdel(map_key, field)

    def get_map_field(
        self, map_key: str, field: str
    ) -> str | int | float | bool | None:
        value = self.client.hget(map_key, field)
        assert not isinstance(value, Awaitable)
        return value

    def get_map_fields(
        self, map_key: str
    ) -> dict[str, str | int | float | bool] | None:
        values = self.client.hgetall(map_key)
        assert not isinstance(values, Awaitable)
        return values