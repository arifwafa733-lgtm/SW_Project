"""Tisla Mobile - desktop version.
Starts the Flask app in the background and shows it in its own window."""
import socket
import threading
import time
import traceback

import webview

TITLE = "Tisla Mobile"


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def wait_until_ready(port, seconds=20):
    end = time.time() + seconds
    while time.time() < end:
        try:
            socket.create_connection(("127.0.0.1", port), timeout=0.5).close()
            return True
        except OSError:
            time.sleep(0.15)
    return False


def error_window(message):
    html = f"""<body style="font-family:Segoe UI,Arial;background:#0f0e0b;color:#ffffff;
    display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
    <div style="max-width:560px;padding:32px;border:1px solid rgba(255,255,255,.4);border-radius:16px;background:#1d1a14">
    <h2 style="color:#ffb84d;margin-top:0">Tisla Mobile</h2>
    <p>The program could not start.</p>
    <pre style="white-space:pre-wrap;color:#dbeafe;font-size:13px">{message}</pre></div></body>"""
    webview.create_window(TITLE, html=html, width=720, height=420)
    webview.start()


def main():
    try:
        from app import app, init_db
        init_db()                      # creates the extra tables / columns if needed
    except Exception:
        error_window(traceback.format_exc(limit=3).replace("<", "&lt;"))
        return

    port = free_port()
    threading.Thread(
        target=lambda: app.run(host="127.0.0.1", port=port, debug=False, use_reloader=False),
        daemon=True,
    ).start()
    if not wait_until_ready(port):
        error_window("The internal server did not start.")
        return

    webview.create_window(TITLE, f"http://127.0.0.1:{port}/login",
                          width=1360, height=840, min_size=(1000, 650))
    webview.start()


if __name__ == "__main__":
    main()
