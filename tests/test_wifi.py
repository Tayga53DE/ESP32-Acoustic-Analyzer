import socket
import hmac
import threading
import unittest
import tempfile
from pathlib import Path
import zlib
from analysis.record import wireless


class WirelessTests(unittest.TestCase):
    def exchange(self, reply, fetch):
        with socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen()
            commands = []
            def serve():
                with server.accept()[0] as client:
                    client.sendall(b'x'*16)
                    packet = client.makefile('rb').read(33)
                    if hmac.compare_digest(packet[1:], hmac.digest(b'test', b'x'*16+packet[:1], 'sha256')):
                        commands.append(packet[:1])
                    client.sendall(reply[:3])
                    client.sendall(reply[3:])
            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            try:
                return wireless(self.messages.append, fetch, server.getsockname(), b'test')
            finally:
                worker.join(2)
                self.assertEqual(commands, [b'G' if fetch else b'R'])

    def setUp(self):
        self.messages = []
        self.data = bytes(range(256)) * 3750
        self.packet = b'PCM48 %08x\n' % zlib.crc32(self.data) + self.data

    def test_record(self):
        self.assertEqual(self.exchange(b'START\r\n'+self.packet, False), self.data)
        self.assertEqual(len(self.messages), 2)

    def test_auto_retry(self):
        with tempfile.TemporaryDirectory() as tmp, socket.socket() as server:
            server.bind(('127.0.0.1', 0))
            server.listen()
            replies = []
            def serve():
                for attempt in range(2):
                    with server.accept()[0] as client, client.makefile('rb') as stream:
                        client.sendall(b'x'*16)
                        replies.append(stream.read(33)[:1])
                        client.sendall(b'CLIP 0123456789abcdef\n')
                        if not attempt:
                            replies.append(stream.read(1))
                            client.sendall(self.packet)
                        replies.append(stream.read(1))
                        if attempt:
                            client.sendall(b'OK\n')
            worker = threading.Thread(target=serve, daemon=True)
            worker.start()
            def get():
                return wireless(self.messages.append, endpoint=server.getsockname(),
                                key=b'test', auto=True, root=Path(tmp))
            with self.assertRaises(RuntimeError):
                get()
            wav = get()
            worker.join(2)
            self.assertEqual(replies, [b'A', b'D', b'K', b'A', b'K'])
            self.assertEqual(wav.read_bytes()[44:], self.data)
            self.assertEqual(list(Path(tmp).rglob('*.wav')), [wav])

    def test_fetch(self):
        self.assertEqual(self.exchange(self.packet, True), self.data)
        self.assertEqual(len(self.messages), 1)

    def test_errors(self):
        for reply in [b'ERR EMPTY\n', self.packet[:-1], self.packet[:-1]+b'x']:
            with self.assertRaises(RuntimeError):
                self.exchange(reply, True)
