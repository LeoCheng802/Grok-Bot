import socket
def _deny(*a, **k):
    raise OSError("network disabled by sitecustomize (offline test)")
socket.socket.connect = _deny
socket.socket.connect_ex = _deny
socket.socket.sendto = _deny
socket.create_connection = _deny
socket.getaddrinfo = _deny
