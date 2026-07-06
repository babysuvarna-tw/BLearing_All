import csv
import re
from urllib.parse import unquote

# Attempt to import the expected mapping file first.
# Fallback to repo_lambda_groups.py if repo_mapping.py is not present.
try:
    from repo_mapping import repo_map
except ImportError:  # pragma: no cover - fallback for local repo structure
    try:
        from repo_lambda_groups import REPO_LAMBDA_MAP as repo_map
    except ImportError as exc:
        raise SystemExit(
            "Missing repo mapping. Expected repo_mapping.py with repo_map."
        ) from exc


# Optional hardcoded URLs (used if CSV and urls.txt are missing).
DEFAULT_URLS = [
    # "https://us-east-1.console.aws.amazon.com/lambda/home?region=us-east-1#/functions/my_lambda?tab=configure",
    # "https://us-east-1.console.aws.amazon.com/ec2/home?region=us-east-1#Instances:instanceId=i-0123456789abcdef0",
]


def load_urls_from_file(file_path: str) -> list[str]:
    """Read URLs from a text file, ignoring blank lines and comments."""
    urls = []
    try:
        with open(file_path, "r", encoding="utf-8") as handle:
            for line in handle:
                cleaned = line.strip()
                if not cleaned or cleaned.startswith("#"):
                    continue
                urls.append(cleaned)
    except FileNotFoundError:
        return []
    return urls


def load_urls_from_csv(file_path: str, column_name: str = "CloudProviderURL") -> list[str]:
    """Read URLs from a CSV column, ignoring empty values."""
    urls = []
    try:
        with open(file_path, "r", encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or column_name not in reader.fieldnames:
                return []
            for row in reader:
                value = (row.get(column_name) or "").strip()
                if value:
                    urls.append(value)
    except FileNotFoundError:
        return []
    except csv.Error:
        return []
    return urls


def build_lambda_lookup(mapping: dict) -> dict[str, str]:
    """Create an inverted map: lambda_function -> repo_name."""
    inverted = {}
    for repo_name, lambda_list in mapping.items():
        for lambda_name in lambda_list:
            # Keep the first repo encountered if duplicates exist.
            inverted.setdefault(lambda_name, repo_name)
    return inverted


def extract_resource_name(url: str) -> tuple[str, str]:
    """
    Extract resource name from a URL.

    - Lambda: match #/functions/<function_name>?tab=configure
    - EC2: match instanceId=<instance_id>
    Returns (resource_name, resource_type).
    """
    if not isinstance(url, str):
        return "", "invalid"

    try:
        # Lambda: function name is between "#/functions/" and the next "?" or end.
        lambda_match = re.search(r"#/functions/([^?]+)", url)
        if lambda_match:
            return unquote(lambda_match.group(1)), "lambda"

        # EC2: instance ID appears right after "instanceId=".
        ec2_match = re.search(r"instanceId=([^&#]+)", url)
        if ec2_match:
            return unquote(ec2_match.group(1)), "ec2"
    except re.error:
        return "", "invalid"

    return "", "unknown"


def resolve_repo_name(resource_name: str, resource_type: str, lookup: dict[str, str]) -> str:
    """Map lambda names to repo; EC2/unknown defaults to N/A."""
    if resource_type == "lambda":
        return lookup.get(resource_name, "Not Mapped")
    if resource_type == "ec2":
        return "N/A"
    return "N/A"


def main() -> None:
    # Prefer the Wiz export CSV if available; fallback to urls.txt.
    urls_from_csv = load_urls_from_csv(
        "Twer_Services_AWS_Vulnerabilities_Report_2026_02_19T05_00_00Z.csv"
    )
    urls_from_file = load_urls_from_file("urls.txt")
    urls = urls_from_csv or urls_from_file or DEFAULT_URLS

    lambda_lookup = build_lambda_lookup(repo_map)

    with open("resource_mapping.csv", "w", newline="", encoding="utf-8") as csvfile:
        writer = csv.writer(csvfile)
        writer.writerow(["CloudProviderURL", "LambdaFunctionName", "RepoName"])

        for url in urls:
            name, resource_type = extract_resource_name(url)
            repo_name = resolve_repo_name(name, resource_type, lambda_lookup)

            # Keep the resource name column populated even for EC2 or unknown types.
            writer.writerow([url, name, repo_name])


if __name__ == "__main__":
    main()
