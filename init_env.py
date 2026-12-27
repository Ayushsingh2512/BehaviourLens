import base64
import secrets
from pathlib import Path

if __name__ == "__main__":
    with Path(".env").open("x") as f:
        f.write(
            f"BL_TOKEN={secrets.token_hex(24)}\nBL_KEY={base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()}\nPOSTGRES_PASSWORD={secrets.token_hex(24)}\nBL_HOSTS=\n"
        )
