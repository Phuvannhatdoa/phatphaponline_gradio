"""Test openrouter_client (không gọi mạng: opener giả)."""
import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import openrouter_client as orc  # noqa: E402


class _Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _opener_ok(text):
    def _open(req, timeout=None):
        payload = json.loads(req.data.decode('utf-8'))
        _open.seen = (req, payload, timeout)
        body = {'choices': [{'message': {'content': text}}]}
        return _Resp(json.dumps(body).encode('utf-8'))
    return _open


class Chat(unittest.TestCase):
    def test_default_model_and_auth_header(self):
        with mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': 'sk-test-xyz'}, clear=False):
            os.environ.pop('OPENROUTER_MODEL', None)
            op = _opener_ok('{"a":1}')
            text, model = orc.chat('hi', timeout=12, _opener=op)
        self.assertEqual(text, '{"a":1}')
        self.assertEqual(model, 'nvidia/nemotron-3.5-lightning:free')
        req, payload, timeout = op.seen
        self.assertEqual(req.get_header('Authorization'), 'Bearer sk-test-xyz')
        self.assertEqual(payload['model'], 'nvidia/nemotron-3.5-lightning:free')
        self.assertEqual(payload['messages'][0]['content'], 'hi')
        self.assertEqual(timeout, 12)

    def test_model_from_env(self):
        with mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': 'k', 'OPENROUTER_MODEL': 'x/y:free'}):
            op = _opener_ok('ok')
            _, model = orc.chat('p', _opener=op)
        self.assertEqual(model, 'x/y:free')

    def test_missing_key_raises(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(orc.OpenRouterError) as cm:
                orc.chat('p', _opener=_opener_ok('x'))
        self.assertEqual(str(cm.exception), 'missing_api_key')

    def test_http_error_does_not_leak_key(self):
        def _boom(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 400, 'bad', {}, io.BytesIO(b''))
        with mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': 'sk-secret'}):
            with self.assertRaises(orc.OpenRouterError) as cm:
                orc.chat('p', _opener=_boom)
        self.assertEqual(str(cm.exception), 'http_400')
        self.assertNotIn('sk-secret', str(cm.exception))

    def test_empty_content_raises(self):
        with mock.patch.dict(os.environ, {'OPENROUTER_API_KEY': 'k'}):
            with self.assertRaises(orc.OpenRouterError):
                orc.chat('p', _opener=_opener_ok('   '))


if __name__ == '__main__':
    unittest.main()
