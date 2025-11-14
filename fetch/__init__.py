"""Fetch module for retrieving and processing IP prefixes and ASN data."""

from .api import (
    PrefixSet,
    collapse_prefixes,
    convert_to_ipv4_blocks,
    convert_to_ipv6_blocks,
    get_asns_for_country,
    get_prefixes_for_asns,
    save_prefixes_to_files,
    split_to_blocks,
    split_to_ipv6_blocks,
)

__all__ = [
    "PrefixSet",
    "collapse_prefixes",
    "convert_to_ipv4_blocks",
    "convert_to_ipv6_blocks",
    "get_asns_for_country",
    "get_prefixes_for_asns",
    "save_prefixes_to_files",
    "split_to_blocks",
    "split_to_ipv6_blocks",
]
