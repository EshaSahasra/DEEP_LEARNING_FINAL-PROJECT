
import http.server
import urllib.request
import urllib.error
import json
import os

# ==========================================
# PAWSENSE SERVER CONFIGURATION
# ==========================================

# Render automatically provides the PORT environment variable
PORT = int(os.environ.get("PORT", 8765))

# Ollama backend URL
# For local development, this defaults to your local Ollama.
# On Render, configure OLLAMA_BACKEND as an environment variable
OLLAMA_BACKEND = os.environ.get(
    "OLLAMA_BACKEND",
    "http://127.0.0.1:11434"
)

# Automatically locate the folder containing server.py
# This avoids hardcoded Windows paths.
WEB_DIR = os.path.dirname(os.path.abspath(__file__))


# ==========================================
# PAWSENSE REQUEST HANDLER
# ==========================================

class PawSenseHandler(http.server.SimpleHTTPRequestHandler):

    def __init__(self, *args, **kwargs):
        super().__init__(
            *args,
            directory=WEB_DIR,
            **kwargs
        )

    # Enable CORS
    def end_headers(self):
        self.send_header(
            'Access-Control-Allow-Origin', '*'
        )
        self.send_header(
            'Access-Control-Allow-Methods',
            'GET, POST, OPTIONS'
        )
        self.send_header(
            'Access-Control-Allow-Headers',
            'Content-Type, bypass-tunnel-reminder'
        )

        super().end_headers()

    # Handle browser preflight requests
    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    # ======================================
    # GET REQUESTS
    # ======================================

    def do_GET(self):

        # Ollama health check
        if self.path in ['/api/tags', '/ollama/status']:

            try:
                with urllib.request.urlopen(
                    f"{OLLAMA_BACKEND}/api/tags",
                    timeout=5
                ) as resp:

                    data = resp.read()

                    self.send_response(200)
                    self.send_header(
                        'Content-Type',
                        'application/json'
                    )
                    self.end_headers()

                    self.wfile.write(data)
                    return

            except Exception as e:

                self.send_response(503)
                self.send_header(
                    'Content-Type',
                    'application/json'
                )
                self.end_headers()

                self.wfile.write(
                    json.dumps({
                        "error": str(e),
                        "status": "Ollama unavailable"
                    }).encode()
                )
                return

        # Serve website files
        super().do_GET()

    # ======================================
    # POST REQUESTS
    # ======================================

    def do_POST(self):

        # Proxy Ollama chat and generate requests
        if (
            self.path.startswith('/api/chat')
            or self.path.startswith('/api/generate')
        ):

            content_length = int(
                self.headers.get('Content-Length', 0)
            )

            body = self.rfile.read(content_length)

            target_url = f"{OLLAMA_BACKEND}{self.path}"

            req = urllib.request.Request(
                target_url,
                data=body,
                headers={
                    'Content-Type': 'application/json'
                },
                method='POST'
            )

            try:

                # Stream Ollama response
                with urllib.request.urlopen(
                    req,
                    timeout=120
                ) as resp:

                    self.send_response(resp.status)

                    self.send_header(
                        'Content-Type',
                        resp.headers.get(
                            'Content-Type',
                            'application/json'
                        )
                    )

                    self.end_headers()

                    while True:

                        chunk = resp.read(1024)

                        if not chunk:
                            break

                        self.wfile.write(chunk)
                        self.wfile.flush()

                    return

            except Exception as e:

                self.send_response(502)

                self.send_header(
                    'Content-Type',
                    'application/json'
                )

                self.end_headers()

                self.wfile.write(
                    json.dumps({
                        "error": f"Ollama proxy error: {str(e)}"
                    }).encode()
                )

                return

        # Handle other POST requests
        super().do_POST()


# ==========================================
# START PAWSENSE SERVER
# ==========================================

if __name__ == '__main__':

    http.server.HTTPServer.allow_reuse_address = True

    server = http.server.ThreadingHTTPServer(
        ('0.0.0.0', PORT),
        PawSenseHandler
    )

    print("------------------------------------")
    print("       PAWSENSE SERVER STARTED")
    print("------------------------------------")
    print(f"Website directory: {WEB_DIR}")
    print(f"Server port: {PORT}")
    print(f"Ollama backend: {OLLAMA_BACKEND}")
    print("------------------------------------")

    server.serve_forever()
