"""Seal a tested installer to the field tester's public certificate for CI transport.

Only ciphertext and JSON receipts can leave the field job. The receiving host
must compare the decrypted installer with the exact-source candidate receipt
and validate the installed set before using any package.
"""
import base64
import json
import os
from pathlib import Path
import re
import sys

from tools.v331_candidate_set import TARGETS, _digest, _unique

CHUNK = 32 * 1024 * 1024


def recipient(body):
    from cryptography import x509
    from cryptography.hazmat.primitives.asymmetric import rsa
    matches = re.findall(r"^Field-Certificate: ([A-Za-z0-9+/=]{256,8192})$", body, re.M)
    if len(matches) != 1:
        raise ValueError("One public field certificate is required")
    cert = x509.load_der_x509_certificate(base64.b64decode(matches[0],validate=True))
    key = cert.public_key()
    if not isinstance(key,rsa.RSAPublicKey) or key.key_size < 3072:
        raise ValueError("Expected a field certificate with an RSA key of at least 3072 bits")
    return cert


def seal(target, source, directory, dest, body):
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.serialization import pkcs7
    from cryptography.hazmat.primitives.ciphers import algorithms
    cert = recipient(body)
    path = directory/TARGETS[target]
    receipt = json.loads((directory/"candidate-receipt.json").read_bytes(),object_pairs_hook=_unique)
    size, digest = _digest(path)
    if (receipt.get("target") != target or receipt.get("source_sha") != source
            or receipt.get("installer_sha256") != digest or receipt.get("installer_bytes") != size
            or receipt.get("public_release_approved") is not False or size > 5*CHUNK-16384):
        raise ValueError("Installer mismatch or unexpected size")
    encoded = (pkcs7.PKCS7EnvelopeBuilder().set_data(path.read_bytes())
               .set_content_encryption_algorithm(algorithms.AES256)
               .add_recipient(cert).encrypt(serialization.Encoding.DER,[pkcs7.PKCS7Options.Binary]))
    if len(encoded) > 5*CHUNK:
        raise ValueError("Transport limit exceeded")
    dest.mkdir()
    for i in range(0,len(encoded),CHUNK):
        (dest/f"part-{i//CHUNK}").write_bytes(encoded[i:i+CHUNK])


if __name__ == "__main__":
    seal(sys.argv[1],os.environ["QA_SHA"],Path("evidence")/sys.argv[1],
         Path("sealed"),json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_bytes())["pull_request"]["body"])
