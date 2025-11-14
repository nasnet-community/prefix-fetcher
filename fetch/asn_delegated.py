"""RIR delegated file parsing for ASN extraction."""

from dataclasses import dataclass

import requests


@dataclass
class RIR:
    """Registry endpoint with its official delegated file URL."""
    name: str
    url: str


@dataclass
class DelegatedRecord:
    """Parsed entry from an RIR's pipe-delimited allocation file."""
    registry: str  # RIR name
    cc: str  # Country code
    type: str  # Record type (asn, ipv4, ipv6)
    start: str  # Start value
    value: str  # Count or size
    date: str  # Allocation date
    status: str  # Allocation status


# Well-known RIR delegated file URLs
RIPE_NCC = RIR(
    name="RIPE NCC",
    url="https://ftp.ripe.net/ripe/stats/delegated-ripencc-latest"
)

APNIC = RIR(
    name="APNIC",
    url="https://ftp.apnic.net/stats/apnic/delegated-apnic-latest"
)

ARIN = RIR(
    name="ARIN",
    url="https://ftp.arin.net/pub/stats/arin/delegated-arin-extended-latest"
)

LACNIC = RIR(
    name="LACNIC",
    url="https://ftp.lacnic.net/pub/stats/lacnic/delegated-lacnic-latest"
)

AFRINIC = RIR(
    name="AFRINIC",
    url="https://ftp.afrinic.net/pub/stats/afrinic/delegated-afrinic-latest"
)

# Maps countries to their primary RIR for reference
COUNTRY_TO_RIR = {
    "IR": RIPE_NCC,  # Iran - Middle East (RIPE NCC coverage)
    "CN": APNIC,     # China - Asia-Pacific (APNIC coverage)
    "RU": RIPE_NCC,  # Russia - Europe/Central Asia (RIPE NCC coverage)
}


class MultiRIRASNFetcher:
    """Downloads and parses ASN data from multiple RIR sources."""

    def __init__(self, timeout: int = 120):
        self.timeout = timeout

    def fetch_asns_for_country(self, country_code: str) -> list[int]:
        """Fetches ASNs for a country from all RIRs for comprehensive coverage."""
        rirs = [RIPE_NCC, APNIC, ARIN, LACNIC, AFRINIC]

        print(f"Fetching ASNs for {country_code} from all RIRs for comprehensive coverage")

        asn_set = set()  # Use set for deduplication

        for rir in rirs:
            print(f"Checking {rir.name} ({rir.url})...")

            try:
                records = self._fetch_delegated_records(rir.url)
                asns = self._extract_asns_for_country(records, country_code)
                print(f"Found {len(asns)} ASNs for {country_code} from {rir.name}")

                # Add to set for deduplication
                asn_set.update(asns)
            except Exception as e:
                print(f"Warning: Failed to fetch from {rir.name}: {e}")
                continue  # Continue with other RIRs even if one fails

        # Convert set back to sorted list
        result = sorted(asn_set)

        print(f"Total unique ASNs for {country_code} across all RIRs: {len(result)}")
        return result

    def fetch_all_supported_countries(self) -> dict[str, list[int]]:
        """Downloads ASN data for Iran, China, and Russia from all RIRs."""
        result = {}

        countries = get_supported_countries()

        for country in countries:
            asns = self.fetch_asns_for_country(country)
            result[country] = asns

        return result

    def _fetch_delegated_records(self, url: str) -> list[DelegatedRecord]:
        """Downloads and parses RIR delegated file."""
        response = requests.get(url, timeout=self.timeout)

        if response.status_code != 200:
            raise Exception(f"HTTP request failed with status: {response.status_code}")

        return self._parse_delegated_file(response.text)

    def _parse_delegated_file(self, content: str) -> list[DelegatedRecord]:
        """Parses the standard RIR delegated file format (pipe-delimited)."""
        records = []

        for line in content.splitlines():
            line = line.strip()

            # Skip comments and empty lines
            if not line or line.startswith("#"):
                continue

            # Skip version and summary lines
            if "|version|" in line or "|summary|" in line:
                continue

            try:
                record = self._parse_delegated_record(line)
                records.append(record)
            except Exception:
                # Skip malformed lines rather than failing completely
                continue

        return records

    def _parse_delegated_record(self, line: str) -> DelegatedRecord:
        """Parses a single delegated record line."""
        parts = line.split("|")
        if len(parts) < 7:
            raise ValueError(f"invalid record format: {line}")

        return DelegatedRecord(
            registry=parts[0],
            cc=parts[1],
            type=parts[2],
            start=parts[3],
            value=parts[4],
            date=parts[5],
            status=parts[6]
        )

    def _extract_asns_for_country(
        self,
        records: list[DelegatedRecord],
        country_code: str
    ) -> list[int]:
        """Extracts valid public ASNs from delegated records, expanding ranges."""
        asns = []

        for record in records:
            # Only process ASN records for the specified country
            if record.type != "asn" or record.cc != country_code:
                continue

            # Skip if status indicates it's not a proper allocation
            if record.status in ("reserved", "available"):
                continue

            try:
                start_asn = int(record.start)
                count = int(record.value)
            except ValueError:
                continue

            # Expand ASN ranges and filter out private/reserved numbers
            for i in range(count):
                asn = start_asn + i
                if self._is_valid_public_asn(asn):
                    asns.append(asn)

        return asns

    def _is_valid_public_asn(self, asn: int) -> bool:
        """Validates ASN against IANA reservations and private ranges."""
        # Filter out reserved and private ASN ranges
        # See: https://www.iana.org/assignments/as-numbers/as-numbers.xhtml

        if asn == 0:
            return False  # Reserved
        if 64512 <= asn <= 65534:
            return False  # Private Use 16-bit
        if asn == 65535:
            return False  # Reserved
        if 4200000000 <= asn <= 4294967294:
            return False  # Private Use 32-bit
        if asn == 4294967295:
            return False  # Reserved

        # Valid public ASN ranges:
        # 1-64511 (16-bit public)
        # 131072-4199999999 (32-bit public, excluding private ranges)

        if 1 <= asn <= 64511:
            return True
        if 131072 <= asn <= 4199999999:
            return True

        return False


def get_rir_for_country(country_code: str) -> tuple[RIR, bool]:
    """Gets the primary RIR for a country code."""
    rir = COUNTRY_TO_RIR.get(country_code)
    return rir, rir is not None


def get_supported_countries() -> list[str]:
    """Returns list of supported country codes."""
    return sorted(COUNTRY_TO_RIR.keys())
