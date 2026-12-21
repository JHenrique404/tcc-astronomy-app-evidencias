"""Confere a instrumentação em uma sessão separada da amostra do TCC."""
import socket

import pytest

import bloqueio_rede


@pytest.mark.parametrize("method", ["connect", "connect_ex"])
def test_bloqueia_conexao_monitora_e_registra(method):
    assert getattr(socket.socket, method) is bloqueio_rede._deny
    with socket.socket() as connection, pytest.raises(AssertionError, match="Conexao real bloqueada"):
        getattr(connection, method)(("127.0.0.1", 9))
