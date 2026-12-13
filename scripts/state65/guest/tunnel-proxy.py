import selectors
import socket
import socketserver
import sys

def relay(source, target):
    with selectors.DefaultSelector() as selector:
        selector.register(source, selectors.EVENT_READ, target)
        selector.register(target, selectors.EVENT_READ, source)
        while True:
            events = selector.select(timeout=30)
            if not events:
                return
            for selected, _ in events:
                chunk = selected.fileobj.recv(16384)
                if not chunk:
                    return
                selected.data.sendall(chunk)

class Forward(socketserver.BaseRequestHandler):
    def handle(self):
        with socket.socket(socket.AF_UNIX if mode == "tcp" else socket.AF_INET) as upstream:
            upstream.connect("judge.sock" if mode == "tcp" else ("127.0.0.1", 2358))
            relay(self.request, upstream)

class TCP(socketserver.ThreadingTCPServer):
    allow_reuse_address = True
    daemon_threads = True

class Unix(socketserver.ThreadingUnixStreamServer):
    daemon_threads = True

mode = sys.argv[1]
with (TCP(("127.0.0.1", 2358), Forward) if mode == "tcp" else Unix("judge.sock", Forward)) as server:
    server.serve_forever()
