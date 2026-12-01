"""Restrict coursework graph execution to loopback Bolt; reject external networking."""
import ipaddress
import sys
from urllib.parse import urlparse
def allowed_host(host):
    if isinstance(host,bytes):host=host.decode('ascii')
    if host=='localhost':return True
    try:return ipaddress.ip_address(host).is_loopback
    except (ValueError,TypeError):return False
def audit(event,args):
    if event=='socket.connect':
        address=args[1]
        if not isinstance(address,tuple) or len(address)<2 or not allowed_host(address[0]) or address[1]!=7687:
            raise PermissionError('Graph task permits only loopback Neo4j port 7687; external networking is disabled.')
    elif event=='socket.getaddrinfo':
        if not allowed_host(args[0]):
            raise PermissionError('External DNS is disabled for this local graph task.')
def install(uri):
    parsed=urlparse(uri)
    if parsed.scheme!='bolt' or not allowed_host(parsed.hostname) or (parsed.port or 7687)!=7687:
        raise ValueError('Use bolt://127.0.0.1:7687 for the local-only graph task.')
    sys.addaudithook(audit)

