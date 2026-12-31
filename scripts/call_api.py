"""Send a complaint. Signed with your AWS credentials unless --unsigned is given.

  python scripts/call_api.py URL events/normal.json [--unsigned]
"""
import json
import sys
import time
import urllib.error
import urllib.request

import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest


def main():
    args = [a for a in sys.argv[1:] if a != "--unsigned"]
    if len(args) != 2 or not args[0].startswith("https://"):
        sys.exit(__doc__)
    url, path = args
    with open(path, "rb") as handle:
        body = handle.read()
    headers = {"Content-Type": "application/json"}
    if "--unsigned" not in sys.argv:
        session = boto3.Session()
        signed = AWSRequest("POST", url, data=body, headers=headers)
        region = url.split(".execute-api.")[1].split(".")[0]
        SigV4Auth(session.get_credentials(), "execute-api", region).add_auth(signed)
        headers = dict(signed.headers)
    started = time.time()
    try:
        with urllib.request.urlopen(
                urllib.request.Request(url, body, headers, method="POST"), timeout=35) as answer:
            status, text = answer.status, answer.read()
    except urllib.error.HTTPError as error:
        status, text = error.code, error.read()
    print(f"HTTP {status} in {time.time() - started:.1f}s")
    try:
        print(json.dumps(json.loads(text), indent=2))
    except ValueError:
        print(text.decode(errors="replace"))


if __name__ == "__main__":
    main()
