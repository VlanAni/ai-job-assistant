from abc import ABC, abstractmethod


class BaseStateStore(ABC):
    @abstractmethod
    async def initialize(self) -> None: ...

    @abstractmethod
    async def get_checkpoint(self, key: str = "hirify") -> int: ...

    @abstractmethod
    async def commit_checkpoint(self, key: str, checkpoint: int) -> None: ...

    @abstractmethod
    async def is_job_seen(self, job_id: str) -> bool: ...

    @abstractmethod
    async def mark_job_seen(self, job_id: str) -> None: ...

    @abstractmethod
    async def close(self) -> None: ...
