import argparse
import requests
import threading
import time
import statistics
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
import json

SYNC_PATH = '/sync'
ASYNC_PATH = '/async'

global_callback_results = {}
class CallbackHandler(BaseHTTPRequestHandler):
    def do_POST(self):
        content_length = int(self.headers['Content-Length'])
        post_data = self.rfile.read(content_length)
        try:
            data = json.loads(post_data)
            req_id = data.get('id')
            global_callback_results[req_id] = time.time()
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'OK')
        except Exception:
            self.send_response(400)
            self.end_headers()


def run_callback_server(port):
    server = HTTPServer(('0.0.0.0', port), CallbackHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


def send_sync_requests(base_url, payload, n):
    latencies = []
    success = 0
    for _ in range(n):
        start = time.time()
        try:
            r = requests.post(base_url + SYNC_PATH, json=payload, timeout=10)
            if r.status_code == 200:
                success += 1
            latencies.append(time.time() - start)
        except Exception:
            latencies.append(time.time() - start)
    return latencies, success


def send_async_requests(base_url, payload, n, callback_url):
    ids = []
    send_times = {}
    success = 0
    for _ in range(n):
        req_id = str(uuid.uuid4())
        send_times[req_id] = time.time()
        data = dict(payload)
        data['callback_url'] = callback_url
        data['req_id'] = req_id
        try:
            r = requests.post(base_url + ASYNC_PATH, json=data, timeout=5)
            if r.status_code == 200:
                ids.append(req_id)
                success += 1
        except Exception:
            pass
    return ids, send_times, success


def main():
    parser = argparse.ArgumentParser(description='Load generator')
    parser.add_argument('--base-url', type=str, required=True, help='Base URL of backend (e.g. http://localhost:8000)')
    parser.add_argument('--mode', type=str, choices=['sync', 'async'], required=True)
    parser.add_argument('--requests', type=int, default=50, help='Number of requests to send')
    parser.add_argument('--callback-port', type=int, default=9000, help='Port for callback server (async only)')
    args = parser.parse_args()

    payload = {'a': 1, 'b': 2, 'c': 3}

    if args.mode == 'sync':
        print(f'Sending {args.requests} sync requests...')
        latencies, success = send_sync_requests(args.base_url, payload, args.requests)
        print(f'Successful responses: {success}/{args.requests}')
        if latencies:
            print('Latency stats (seconds):')
            for p in [50, 95, 99]:
                print(f'  p{p}: {statistics.quantiles(latencies, n=100)[p-1]:.4f}')
    else:
        print(f'Starting callback server on port {args.callback_port}...')
        server = run_callback_server(args.callback_port)
        callback_url = f'http://localhost:{args.callback_port}/'
        print(f'Sending {args.requests} async requests...')
        ids, send_times, success = send_async_requests(args.base_url, payload, args.requests, callback_url)
        print(f'Successful async requests sent: {success}/{args.requests}')
        print('Waiting for callbacks...')
        received = set()
        t0 = time.time()
        while len(received) < len(ids) and time.time() - t0 < 30:
            for req_id in ids:
                if req_id in global_callback_results:
                    received.add(req_id)
            time.sleep(0.2)
        ttc = [global_callback_results[req_id] - send_times[req_id] for req_id in received]
        print(f'Callbacks received: {len(received)}/{len(ids)}')
        if ttc:
            print('Time-to-callback stats (seconds):')
            for p in [50, 95, 99]:
                print(f'  p{p}: {statistics.quantiles(ttc, n=100)[p-1]:.4f}')
        else:
            print('No callbacks received.')
        server.shutdown()

if __name__ == '__main__':
    main()
