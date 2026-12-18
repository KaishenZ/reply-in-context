"""Launch with a hidden key prompt. Nothing is persisted and no public link is opened."""

import getpass
import os
import sys

if __name__ == "__main__":
    if not os.environ.get("OPENROUTER_API_KEY"):
        if not sys.stdin.isatty():
            sys.exit("Run from an interactive terminal or set OPENROUTER_API_KEY in your environment.")
        secret = getpass.getpass("OpenRouter key (hidden, press Return to cancel): ").strip()
        if not secret:
            sys.exit("Cancelled.")
        os.environ["OPENROUTER_API_KEY"] = secret
        del secret
    import app

    app.build().queue(max_size=8).launch(
        server_name="127.0.0.1",
        share=False,
        inbrowser=True,
        show_api=False,
        show_error=False,
        enable_monitoring=False,
    )
