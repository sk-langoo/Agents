"""Replay must not call the provider, with external socket connects denied here."""
import ipaddress
import socket
import time
from fastapi.testclient import TestClient
import backend.main as main


def test_replay_without_provider_or_external_connect(monkeypatch, missing_browser):
    for name in ('OPENAI_API_KEY', 'OPENAI_MODEL_FAST', 'OPENAI_MODEL_CODE'):
        monkeypatch.delenv(name, raising=False)
    async def forbidden_provider(*args, **kwargs):
        raise AssertionError('Replay attempted a provider call')
    monkeypatch.setattr(main, 'openai_call', forbidden_provider)
    original_connect = socket.socket.connect
    def guarded_connect(sock, address):
        if isinstance(address, tuple):
            host = address[0]
            try: local = ipaddress.ip_address(host).is_loopback
            except ValueError: local = host == 'localhost'
            if not local: raise OSError('External network denied by offline test')
        return original_connect(sock, address)
    monkeypatch.setattr(socket.socket, 'connect', guarded_connect)
    with TestClient(main.app) as client:
        run_id = client.post('/api/runs', json={'problem':'Reconcile supplier delivery commitments against production requirements', 'mode':'replay'}).json()['id']
        deadline = time.monotonic() + 45
        while time.monotonic() < deadline:
            run = client.get('/api/runs/'+run_id).json()
            if run['status'] != 'RUNNING': break
            time.sleep(.05)
        assert run['status'] == 'NEEDS_HUMAN_REVIEW'
        assert run['budget']['calls'] == 0
        assert run['versions'] and run['versions'][-1]['report']['passed']
        assert client.get('/api/runs/'+run_id+'/sample').status_code == 403
