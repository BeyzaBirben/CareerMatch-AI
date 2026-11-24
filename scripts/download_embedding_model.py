import argparse
import json

from careermatch.matching.embeddings.acquisition import acquire_model
from careermatch.matching.embeddings.exceptions import EmbeddingError


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Acquire only the reviewed pinned multilingual E5 Small."
    )
    parser.parse_args()
    try:
        manifest = acquire_model()
    except EmbeddingError as error:
        parser.exit(2, str(error) + "\n")
    print(json.dumps(manifest, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
