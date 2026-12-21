"""Bloqueia conexoes reais durante a validacao, sem alterar a aplicacao."""
import json
import os
import socket
from pathlib import Path

_attempts = []
_originals = {name: getattr(socket.socket, name) for name in ("connect", "connect_ex")}


def _deny(self, address):
    _attempts.append(repr(address))
    raise AssertionError("Conexao real bloqueada pela validacao do TCC")


def pytest_sessionstart(session):
    socket.socket.connect = _deny
    socket.socket.connect_ex = _deny


def pytest_sessionfinish(session, exitstatus):
    for name, method in _originals.items():
        setattr(socket.socket, name, method)
    target = os.environ.get("TCC_NETWORK_REPORT")
    if target:
        Path(target).write_text(json.dumps({
            "policy": "socket.connect e connect_ex bloqueados",
            "attempt_count": len(_attempts),
            "attempts": _attempts,
            "pytest_exit_code": int(exitstatus),
        }, indent=2), encoding="utf-8")
