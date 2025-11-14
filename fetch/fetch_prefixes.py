"""BGP prefix fetching from bgp.tools API."""

import json
import time
from dataclasses import dataclass
from ipaddress import IPv4Network, IPv6Network, ip_network
from typing import Union

import requests

BGP_TOOLS_URL = "https://bgp.tools/table.jsonl"
USER_AGENT = "compassvpn-prefix-fetcher bgp.tools"
MAX_RETRIES = 4
RETRY_DELAY = 1.0


@dataclass
class Prefix:
    """BGP route entry with its announcing ASN."""
    cidr: Union[IPv4Network, IPv6Network]
    asn: int


def fetch_with_retry_simple(timeout: int = 30) -> list[Prefix]:
    """Downloads the full BGP table with exponential backoff on failures."""
    last_error = None

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return fetch_prefixes_simple(timeout)
        except Exception as e:
            last_error = e
            if attempt < MAX_RETRIES:
                delay = attempt * RETRY_DELAY
                time.sleep(delay)

    raise Exception(f"all {MAX_RETRIES} attempts failed: {last_error}") from last_error


def fetch_prefixes_simple(timeout: int = 30) -> list[Prefix]:
    """Streams and parses JSONL BGP data from bgp.tools."""
    headers = {"User-Agent": USER_AGENT}

    response = requests.get(BGP_TOOLS_URL, headers=headers, timeout=timeout, stream=True)

    if response.status_code != 200:
        raise Exception(f"HTTP {response.status_code}: {response.reason}")

    prefixes = []

    for line in response.iter_lines(decode_unicode=True):
        line = line.strip()
        if not line:
            continue

        try:
            data = json.loads(line)
            cidr = ip_network(data["CIDR"])
            asn = int(data["ASN"])
            prefixes.append(Prefix(cidr=cidr, asn=asn))
        except (json.JSONDecodeError, KeyError, ValueError):
            # Skip malformed lines
            continue

    return prefixes


def filter_by_asn(
    prefixes: list[Prefix],
    asns: list[int]
) -> tuple[list[Union[IPv4Network, IPv6Network]], list[Union[IPv4Network, IPv6Network]]]:
    """Extracts prefixes announced by target ASNs and sorts by IP family."""
    asn_set = set(asns)
    v4 = []
    v6 = []

    for prefix in prefixes:
        if prefix.asn not in asn_set:
            continue

        if prefix.cidr.version == 4:
            v4.append(prefix.cidr)
        elif prefix.cidr.version == 6:
            v6.append(prefix.cidr)

    # Sort by network address for deterministic ordering
    v4.sort(key=lambda x: (x.prefixlen, int(x.network_address)))
    v6.sort(key=lambda x: (x.prefixlen, int(x.network_address)))

    return v4, v6
