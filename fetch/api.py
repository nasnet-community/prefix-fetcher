"""Main API for fetching and saving IP prefixes."""

from dataclasses import dataclass
from ipaddress import IPv4Network, IPv6Network, collapse_addresses
from pathlib import Path
from typing import Union

from .asn_delegated import MultiRIRASNFetcher
from .fetch_prefixes import fetch_with_retry_simple, filter_by_asn


@dataclass
class PrefixSet:
    """Container for country-specific prefix results."""
    ipv4: list[Union[IPv4Network, IPv6Network]]
    ipv6: list[Union[IPv4Network, IPv6Network]]


def get_asns_for_country(country: str) -> list[int]:
    """Downloads ASN allocations from the appropriate RIR for a country."""
    fetcher = MultiRIRASNFetcher()
    return fetcher.fetch_asns_for_country(country)


def convert_to_ipv4_blocks(prefixes: list[Union[IPv4Network, IPv6Network]]) -> list[IPv4Network]:
    """Deduplicates and normalizes IPv4 prefixes into /24 blocks."""
    if not prefixes:
        return []

    block_set = set()

    for prefix in prefixes:
        if prefix.version != 4:
            continue

        for block in split_to_blocks(prefix):
            block_set.add(block)

    result = sorted(block_set, key=lambda x: (x.prefixlen, int(x.network_address)))
    return result


def split_to_blocks(prefix: IPv4Network) -> list[IPv4Network]:
    """Breaks down larger prefixes into /24 chunks for consistency."""
    if prefix.prefixlen >= 24:
        # Already /24 or smaller - just align to /24 boundary
        network_int = int(prefix.network_address)
        # Zero out the last octet to align to /24 boundary
        aligned_int = (network_int >> 8) << 8
        block = IPv4Network(f"{IPv4Network((aligned_int, 32)).network_address}/24")
        return [block]

    # Split larger blocks (e.g., /16, /20) into multiple /24s using subnets()
    return list(prefix.subnets(new_prefix=24))


def convert_to_ipv6_blocks(prefixes: list[Union[IPv4Network, IPv6Network]]) -> list[IPv6Network]:
    """Deduplicates and normalizes IPv6 prefixes into /48 blocks."""
    if not prefixes:
        return []

    block_set = set()

    for prefix in prefixes:
        if prefix.version != 6:
            continue

        for block in split_to_ipv6_blocks(prefix):
            block_set.add(block)

    result = sorted(block_set, key=lambda x: (x.prefixlen, int(x.network_address)))
    return result


def split_to_ipv6_blocks(prefix: IPv6Network) -> list[IPv6Network]:
    """Breaks down larger IPv6 prefixes into /48 chunks for consistency."""
    if prefix.prefixlen >= 48:
        # Already /48 or smaller - just align to /48 boundary
        network_int = int(prefix.network_address)
        # Zero out the lower 80 bits to align to /48 boundary
        aligned_int = (network_int >> 80) << 80
        block = IPv6Network(f"{IPv6Network((aligned_int, 128)).network_address}/48")
        return [block]

    # Split larger blocks (e.g., /32, /40) into multiple /48s using subnets()
    return list(prefix.subnets(new_prefix=48))


def collapse_prefixes(prefixes: list[Union[IPv4Network, IPv6Network]]) -> list[Union[IPv4Network, IPv6Network]]:
    """Collapses prefixes into the shortest possible aggregated form."""
    if not prefixes:
        return []

    # collapse_addresses returns an iterator, convert to list and sort
    collapsed = list(collapse_addresses(prefixes))
    collapsed.sort(key=lambda x: (x.prefixlen, int(x.network_address)))
    return collapsed


def get_prefixes_for_asns(asns: list[int], convert_to_blocks: bool = False) -> PrefixSet:
    """Downloads BGP prefixes and optionally converts to fixed-size blocks."""
    if not asns:
        return PrefixSet(ipv4=[], ipv6=[])

    bgp_prefixes = fetch_with_retry_simple(timeout=30)

    ipv4, ipv6 = filter_by_asn(bgp_prefixes, asns)

    if convert_to_blocks:
        ipv4 = convert_to_ipv4_blocks(ipv4)
        ipv6 = convert_to_ipv6_blocks(ipv6)

    return PrefixSet(ipv4=ipv4, ipv6=ipv6)


def save_prefixes_to_files(country: str, prefixes: PrefixSet, suffix: str = "") -> None:
    """Writes results to standard format files with progress feedback."""
    country_lower = country.lower()

    ipv4_file = f"{country_lower}_prefixes_v4{suffix}.txt"
    _write_prefixes_to_file(ipv4_file, prefixes.ipv4)
    print(f"IPv4 prefixes written to: {ipv4_file} ({len(prefixes.ipv4)} entries)")

    ipv6_file = f"{country_lower}_prefixes_v6{suffix}.txt"
    _write_prefixes_to_file(ipv6_file, prefixes.ipv6)
    print(f"IPv6 prefixes written to: {ipv6_file} ({len(prefixes.ipv6)} entries)")


def _write_prefixes_to_file(
    filename: str,
    prefixes: list[Union[IPv4Network, IPv6Network]]
) -> None:
    """Writes prefixes to a file, one per line."""
    path = Path(filename)
    with path.open("w") as f:
        for prefix in prefixes:
            f.write(f"{prefix}\n")
