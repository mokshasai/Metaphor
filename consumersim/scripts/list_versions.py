"""List existing local dataset versions without exposing response text."""
from src.dataset_versions import list_versions

if __name__ == "__main__":
    for item in list_versions():
        print(f"{item['version_id']} | {item['response_count']} profiles | {item['original_filename']} | {item['created_at_utc']}")
