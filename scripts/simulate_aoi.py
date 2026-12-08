"""Local synthetic AOI sender. Keep keys out of argv and logs."""

import argparse
import getpass
import http.client
import json
import os
from datetime import UTC, datetime
from uuid import uuid4


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("order_no")
    parser.add_argument("--round", type=int, default=1)
    parser.add_argument("--defect", help="Send NG with this defect code")
    parser.add_argument(
        "--retry",
        action="store_true",
        help="Replay the exact event and verify the receipt",
    )
    args = parser.parse_args()
    key = os.getenv("AOI_KEY") or getpass.getpass("AOI key: ")
    data = {
        "event_id": uuid4().hex,
        "order_no": args.order_no,
        "round": args.round,
        "inspected_at": datetime.now(UTC).isoformat(),
        "result": "NG" if args.defect else "OK",
        "defect_code": args.defect,
    }
    receipt = None
    for _ in range(2 if args.retry else 1):
        conn = http.client.HTTPConnection("127.0.0.1", 8000, timeout=10)
        try:
            conn.request(
                "POST",
                "/api/v1/aoi/inspections",
                json.dumps(data),
                {"Authorization": "Bearer " + key, "Content-Type": "application/json"},
            )
            response = conn.getresponse()
            if response.status != 200:
                raise SystemExit(f"AOI HTTP {response.status}")
            current = json.loads(response.read())["id"]
            if receipt and current != receipt:
                raise SystemExit("Replay returned a different receipt")
            receipt = current
            print(data["result"], receipt)
        finally:
            conn.close()


if __name__ == "__main__":
    main()
