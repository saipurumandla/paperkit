import logging
import time
from ipaddress import ip_address, ip_network

from redis.exceptions import RedisError

from paperkit import jobs, settings

MINUTE = 60
log = logging.getLogger('paperkit')


def group(address):
    """One home has a whole block of IPv6 addresses, so they count as one."""
    try:
        if ip_address(address).version == 6:
            return str(ip_network(f'{address}/64', strict=False))
    except ValueError:
        return 'unknown'
    return address


def seconds_to_wait(address):
    """Counts this request. Returns 0 when it is allowed."""
    if not settings.PER_MINUTE:
        return 0
    now = time.time()
    key = f'paperkit:limit:{group(address)}:{int(now // MINUTE)}'
    try:
        pipe = jobs.connection.pipeline()
        pipe.incr(key)
        pipe.expire(key, 2 * MINUTE)
        count = pipe.execute()[0]
    except RedisError as e:
        # quick tools must work without redis
        log.warning('cant count requests: %s', e)
        return 0
    if count <= settings.PER_MINUTE:
        return 0
    return MINUTE - int(now % MINUTE)
