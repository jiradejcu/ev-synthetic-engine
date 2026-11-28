"""Serve the public download page, with byte ranges for audio playback and APKs."""
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse
import functools
import re

class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map,
                      '.apk': 'application/vnd.android.package-archive', '.wav': 'audio/wav'}

    def list_directory(self, path):
        self.send_error(404)
        return None

    def end_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        self.send_header('Content-Security-Policy', "default-src 'self'; script-src 'self'; style-src 'self'; media-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'self'")
        super().end_headers()

    def send_head(self):
        self.remaining = None
        route = urlsplit(self.path).path
        if route in ('/run', '/run/'):
            self.send_response(302)
            self.send_header('Location', '/#listen')
            self.send_header('Content-Length', '0')
            self.end_headers()
            return None
        if route == '/healthz':
            from io import BytesIO
            body = b'{"status":"ok"}\n'
            self.send_response(200)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            return BytesIO(body)
        path = Path(self.translate_path(self.path))
        root = Path(self.directory).resolve()
        try:
            path.resolve().relative_to(root)
        except ValueError:
            self.send_error(404)
            return None
        if path.is_dir():
            path = path / 'index.html'
        if not path.is_file():
            self.send_error(404)
            return None
        try:
            file = path.open('rb')
        except OSError:
            self.send_error(404)
            return None
        size = path.stat().st_size
        start, end = 0, size - 1
        requested = self.headers.get('Range')
        if requested:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', requested)
            valid = bool(match and any(match.groups()) and size > 0)
            if valid:
                first, last = match.groups()
                if first:
                    start = int(first)
                    end = min(int(last), size - 1) if last else size - 1
                else:
                    start = max(0, size - int(last))
                valid = 0 <= start <= end < size
            if not valid:
                file.close()
                self.send_response(416)
                self.send_header('Content-Range', f'bytes */{size}')
                self.send_header('Content-Length', '0')
                self.end_headers()
                return None
        self.remaining = max(0, end - start + 1)
        self.send_response(206 if requested else 200)
        self.send_header('Content-Type', self.guess_type(str(path)))
        self.send_header('Content-Length', str(self.remaining))
        self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Last-Modified', self.date_time_string(path.stat().st_mtime))
        self.send_header('Cache-Control', 'public, max-age=3600' if path.suffix in ('.apk', '.wav') else 'no-cache')
        if requested:
            self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        if path.suffix == '.apk':
            self.send_header('Content-Disposition', f'attachment; filename="{path.name}"')
        self.end_headers()
        file.seek(start)
        return file

    def copyfile(self, source, outputfile):
        if self.remaining is None:
            return super().copyfile(source, outputfile)
        remaining = self.remaining
        try:
            while remaining:
                chunk = source.read(min(65536, remaining))
                if not chunk:
                    break
                outputfile.write(chunk)
                remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8900)
    args = parser.parse_args()
    directory = Path(__file__).resolve().parent / 'dist'
    if not (directory / 'index.html').is_file():
        raise SystemExit('Run web/prepare.py first')
    server = ThreadingHTTPServer(('127.0.0.1', args.port), functools.partial(Handler, directory=str(directory)))
    print(f'Serving EV Synthetic Engine at http://127.0.0.1:{args.port}', flush=True)
    server.serve_forever()

if __name__ == '__main__':
    main()
