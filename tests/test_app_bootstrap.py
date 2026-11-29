"""初始管理员账号的创建策略（``main._seed_admin``）。

2026-11 起不再随机生成初始密码：管理员账号只在显式设置
``CAMPUSCLEAR_BOOTSTRAP_PASSWORD`` 时创建，没设就跳过并给出警告。
这里把三条路径钉死：环境变量建号、无环境变量跳过、已有账号不重建。
"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from campusclear.main import _seed_admin

ENV_KEY = "CAMPUSCLEAR_BOOTSTRAP_PASSWORD"


class _FakeStore:
    """最小化的 CameraStore 替身：只记录 create_user 调用。"""

    def __init__(self, users: list[str] | None = None):
        self._users = list(users or [])
        self.created: list[tuple] = []

    def list_users(self):
        return list(self._users)

    def create_user(self, username, password_hash, role="user"):
        self.created.append((username, password_hash, role))
        self._users.append(username)


def _settings(password: str | None, admin: str = "admin"):
    return SimpleNamespace(bootstrap_admin=admin, bootstrap_password=password)


@pytest.fixture(autouse=True)
def _isolate_env(monkeypatch):
    """每个用例都从「没配过初始密码」的状态出发。"""
    monkeypatch.delenv(ENV_KEY, raising=False)


def test_seed_admin_creates_admin_from_env():
    store = _FakeStore()
    settings = _settings("MyOwnPassw0rd!")

    _seed_admin(settings, store)

    assert len(store.created) == 1
    username, password_hash, role = store.created[0]
    assert username == "admin"
    assert role == "admin"
    # 库里存的是 Argon2 哈希，绝不能是明文
    assert password_hash != "MyOwnPassw0rd!"
    assert len(password_hash) >= 30


def test_seed_admin_skips_without_env(caplog):
    """没设环境变量：不建账号、不生成任何密码，只给部署者一条可操作的警告。"""
    store = _FakeStore()

    with caplog.at_level("WARNING"):
        _seed_admin(_settings(None), store)

    assert store.created == []
    assert "CAMPUSCLEAR_BOOTSTRAP_PASSWORD" in caplog.text


def test_seed_admin_skips_when_users_exist(monkeypatch):
    """已有账号时不重建，也不动环境变量之外的任何东西。"""
    monkeypatch.setenv(ENV_KEY, "WhateverPass1!")
    store = _FakeStore(users=["admin"])

    _seed_admin(_settings("WhateverPass1!"), store)

    assert store.created == []
