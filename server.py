import http.server
import urllib.request
import urllib.error
import json
import os

PORT = 8765
OLLAMA_BACKEND = "http://127.0.0.1:11434"
WEB_DIR = r"C:\Users\SAISRAVAN V\.gemini\antigravity\scratch\paws-and-care"

class PawSenseHandler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=WEB_DIR, **kwargs)

    def end_headers(self):
        # Enable CORS for any client
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, bypass-tunnel-reminder')
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        # Proxy Ollama health check
        if self.path == '/api/tags' or self.path == '/ollama/status':
            try:
                with urllib.request.urlopen(f"{OLLAMA_BACKEND}/api/tags", timeout=5) as resp:
                    data = resp.read()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json')
                    self.end_headers()
                    self.wfile.write(data)
                    return
            except Exception as e:
                self.send_response(503)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
                return
        
        # Default static file serving
        super().do_GET()

    def do_POST(self):
        # Reverse proxy /api/chat and /api/generate directly to local Ollama!
        if self.path.startswith('/api/chat') or self.path.startswith('/api/generate'):
            content_length = int(self.headers.get('Content-Length', 0))
            body = self.rfile.read(content_length)

            target_url = f"{OLLAMA_BACKEND}{self.path}"
            req = urllib.request.Request(
                target_url,
                data=body,
                headers={'Content-Type': 'application/json'},
                method='POST'
            )

            try:
                # Open connection to Ollama and stream back response chunks
                with urllib.request.urlopen(req, timeout=120) as resp:
                    self.send_response(resp.status)
                    self.send_header('Content-Type', resp.headers.get('Content-Type', 'application/json'))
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
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(json.dumps({"error": f"Ollama proxy error: {str(e)}"}).encode())
                return

        super().do_POST()

if __name__ == '__main__':
    http.server.HTTPServer.allow_reuse_address = True
    server = http.server.HTTPServer(('0.0.0.0', PORT), PawSenseHandler)
    print(f"Paw Sense Proxy Server running on port {PORT} with Ollama reverse-proxy")
    server.serve_forever()
