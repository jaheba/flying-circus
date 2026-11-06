import io
import sys
import time
import unittest

from flying_circus.workers import CPythonWorker, read_exact


class WorkerTests(unittest.TestCase):
    def test_partial_frame_eof(self):
        with self.assertRaises(EOFError):
            read_exact(io.BytesIO(b'ab'), 4)
        self.assertEqual(read_exact(io.BytesIO(b'abcd'), 4), b'abcd')

    def test_cpython_session_reset_and_output(self):
        with CPythonWorker(sys.executable, 5) as worker:
            worker.ready()
            worker.configure('test.py')
            self.assertEqual(worker.run("value = 42\nprint(value)", 'test.py'), ('42\n', ''))
            worker.configure('test.py')
            self.assertEqual(worker.run("print('value' in globals())", 'test.py'), ('False\n', ''))
            with self.assertRaisesRegex(RuntimeError, 'ValueError: expected'):
                worker.run("raise ValueError('expected')", 'test.py')
        self.assertIsNotNone(worker.process.poll())

    def test_deadline_kills_worker(self):
        with CPythonWorker(sys.executable, 5) as worker:
            worker.ready()
            worker.configure('test.py')
            worker.timeout = 0.05
            started = time.perf_counter()
            with self.assertRaises(TimeoutError):
                worker.run('while True: pass', 'test.py')
            self.assertLess(time.perf_counter() - started, 2)
            self.assertIsNotNone(worker.process.poll())


class MontyProtocolTests(unittest.TestCase):
    def test_negotiates_supported_protocol_on_fresh_child(self):
        import tempfile
        from pathlib import Path
        from flying_circus.workers import MontyWorker

        source = '''
import struct
import sys
from flying_circus.protocol import monty_pb2 as pb
from flying_circus.workers import read_exact
version = int(sys.argv[1])
while True:
    size, = struct.unpack('<I', read_exact(sys.stdin.buffer, 4))
    request = pb.ParentRequest.FromString(read_exact(sys.stdin.buffer, size))
    rejected = request.WhichOneof('kind') == 'configure' and request.configure.protocol_version != version
    if rejected:
        event = pb.ChildEvent(fatal_error=pb.FatalError(message=f'unsupported protocol version {request.configure.protocol_version} (server supports protocol version {version}, try updating)'))
    elif request.WhichOneof('kind') == 'feed':
        event = pb.ChildEvent(function_call=pb.FunctionCall(function_name='bytearray'))
    else:
        event = pb.ChildEvent(ok=pb.Ok())
    payload = event.SerializeToString()
    sys.stdout.buffer.write(struct.pack('<I', len(payload)) + payload)
    sys.stdout.buffer.flush()
    if rejected:
        break
'''
        with tempfile.TemporaryDirectory() as directory:
            helper = Path(directory) / 'server.py'
            helper.write_text(source)
            for version in (5, 6, 7):
                with self.subTest(version=version), MontyWorker(sys.executable, 5, [str(helper), str(version)]) as worker:
                    worker.ready()
                    self.assertEqual(worker.protocol_version, version)
                    worker.configure('benchmark.py')
                    worker.reset()
                    with self.assertRaisesRegex(RuntimeError, 'ExternalCall: bytearray'):
                        worker.run('bytearray()', 'benchmark.py')
            with MontyWorker(sys.executable, 5, [str(helper), '8']) as worker:
                with self.assertRaisesRegex(RuntimeError, 'server supports protocol version 8'):
                    worker.ready()
