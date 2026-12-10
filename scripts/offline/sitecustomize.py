import ipaddress
import os
import sys


def check_network(event, args):
    if event in {"socket.connect", "socket.sendto", "socket.sendmsg", "socket.getnameinfo"}:
        address = args[0] if event == "socket.getnameinfo" else args[-1]
        if not isinstance(address, tuple):
            return
        host = address[0]
    elif event in {"socket.getaddrinfo", "socket.gethostbyname", "socket.gethostbyaddr"}:
        host = args[0]
    else:
        return
    if isinstance(host, bytes):
        host = host.decode("ascii", errors="replace")
    if host is None or str(host).lower() in {"localhost", "localhost."}:
        return
    try:
        if ipaddress.ip_address(host).is_loopback:
            return
    except ValueError:
        pass
    with open(os.environ["CAREERMATCH_DENIAL_LOG"], "a", encoding="ascii") as log:
        log.write(event + "\n")
    raise PermissionError("External networking is disabled during tests")


if "CAREERMATCH_DENIAL_LOG" in os.environ:
    sys.addaudithook(check_network)
