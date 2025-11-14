"""prefix-fetcher - Fetch IP prefixes for countries."""

import argparse
import sys

from fetch import (
    collapse_prefixes,
    get_asns_for_country,
    get_prefixes_for_asns,
    save_prefixes_to_files,
    PrefixSet,
)


def main():
    parser = argparse.ArgumentParser(
        description="prefix-fetcher - Fetch IP prefixes for countries",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Output files:
  Regular form (always generated):
    ir_prefixes_v4.txt, ir_prefixes_v6.txt
    cn_prefixes_v4.txt, cn_prefixes_v6.txt
    ru_prefixes_v4.txt, ru_prefixes_v6.txt

  Collapsed form (always generated - shortest aggregated prefixes):
    ir_prefixes_v4_collapsed.txt, ir_prefixes_v6_collapsed.txt
    cn_prefixes_v4_collapsed.txt, cn_prefixes_v6_collapsed.txt
    ru_prefixes_v4_collapsed.txt, ru_prefixes_v6_collapsed.txt

  Split form (only with --split flag - IPv4 as /24 blocks, IPv6 as /48 blocks):
    ir_prefixes_v4_split.txt, ir_prefixes_v6_split.txt
    cn_prefixes_v4_split.txt, cn_prefixes_v6_split.txt
    ru_prefixes_v4_split.txt, ru_prefixes_v6_split.txt
        """,
    )

    parser.add_argument(
        "--fetch-ir",
        action="store_true",
        help="Fetch IP prefixes for Iran (IR)"
    )
    parser.add_argument(
        "--fetch-cn",
        action="store_true",
        help="Fetch IP prefixes for China (CN)"
    )
    parser.add_argument(
        "--fetch-ru",
        action="store_true",
        help="Fetch IP prefixes for Russia (RU)"
    )
    parser.add_argument(
        "--split",
        action="store_true",
        help="Also generate split form files (IPv4 as /24 blocks, IPv6 as /48 blocks)"
    )

    args = parser.parse_args()

    if not (args.fetch_ir or args.fetch_cn or args.fetch_ru):
        print("Error: Please specify one of --fetch-ir, --fetch-cn, or --fetch-ru\n", file=sys.stderr)
        parser.print_help()
        sys.exit(1)

    if args.fetch_ir:
        try:
            fetch_and_save_prefixes("IR", args.split)
        except Exception as e:
            print(f"Failed to fetch Iran prefixes: {e}", file=sys.stderr)
            sys.exit(1)

    if args.fetch_cn:
        try:
            fetch_and_save_prefixes("CN", args.split)
        except Exception as e:
            print(f"Failed to fetch China prefixes: {e}", file=sys.stderr)
            sys.exit(1)

    if args.fetch_ru:
        try:
            fetch_and_save_prefixes("RU", args.split)
        except Exception as e:
            print(f"Failed to fetch Russia prefixes: {e}", file=sys.stderr)
            sys.exit(1)


def fetch_and_save_prefixes(country: str, generate_split: bool = False) -> None:
    """Fetches ASNs and prefixes for a country and saves to files."""
    print(f"Fetching prefixes for {country}...")

    # Get ASNs from RIR
    asns = get_asns_for_country(country)
    print(f"Found {len(asns)} ASNs for {country}")

    # Fetch BGP prefixes (regular form)
    prefixes = get_prefixes_for_asns(asns, convert_to_blocks=False)
    print(f"Found {len(prefixes.ipv4)} IPv4 and {len(prefixes.ipv6)} IPv6 prefixes")

    # Save regular prefixes to files
    save_prefixes_to_files(country, prefixes)

    # Optionally fetch and save split form (IPv4 as /24 blocks, IPv6 as /48 blocks)
    if generate_split:
        prefixes_split = get_prefixes_for_asns(asns, convert_to_blocks=True)
        print(f"Found {len(prefixes_split.ipv4)} IPv4 /24 blocks and {len(prefixes_split.ipv6)} IPv6 /48 blocks for split form")
        save_prefixes_to_files(country, prefixes_split, suffix="_split")

    # Create and save collapsed form (shortest aggregated prefixes)
    collapsed_ipv4 = collapse_prefixes(prefixes.ipv4)
    collapsed_ipv6 = collapse_prefixes(prefixes.ipv6)
    print(f"Collapsed to {len(collapsed_ipv4)} IPv4 and {len(collapsed_ipv6)} IPv6 prefixes")

    prefixes_collapsed = PrefixSet(ipv4=collapsed_ipv4, ipv6=collapsed_ipv6)
    save_prefixes_to_files(country, prefixes_collapsed, suffix="_collapsed")

    print("Prefixes saved successfully")


if __name__ == "__main__":
    main()
