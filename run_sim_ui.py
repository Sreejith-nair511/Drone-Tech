"""
HomingSim — Flight Data Platform
Entry point for local and cloud (Render/Railway) deployment.
"""
import os
import json
import threading
import time
import webbrowser
from http.server import HTTPServer, SimpleHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse, parse_qs
import sys

sys.path.append(str(Path(__file__).parent))
from sim_standalone import Simulation, sim


class SimHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory="web_ui", **kwargs)

    def do_GET(self):
        parsed = urlparse(self.path)

        if parsed.path == '/api/state':
            self._json(sim.get_state())

        elif parsed.path == '/api/datalog':
            datalog = []
            if sim.drones:
                drone = sim.drones[0]
                t0 = drone.history['time'][0] if drone.history['time'] else 0
                for i in range(len(drone.history['time'])):
                    datalog.append({
                        'time':  round(drone.history['time'][i] - t0, 3),
                        'x':     drone.history['x'][i],
                        'y':     drone.history['y'][i],
                        'z':     drone.history['z'][i],
                        'est_x': drone.history['est_x'][i],
                        'est_y': drone.history['est_y'][i],
                        'est_z': drone.history['est_z'][i],
                        'heading': drone.yaw,
                        'mode':  drone.history['mode'][i],
                        'range': drone.history['range'][i],
                    })
            self._json(datalog)

        elif parsed.path == '/api/control':
            q = parse_qs(parsed.query)
            action = q.get('action', [''])[0]
            if action == 'start':
                sim.start()
            elif action == 'pause':
                sim.pause()
            elif action == 'stop':
                sim.stop()
            elif action == 'load':
                scenario = q.get('scenario', ['s1'])[0]
                files = {
                    's1': 'scenarios/s1_clear.json',
                    's2': 'scenarios/s2_optical_blocked.json',
                }
                sim.load_scenario(files.get(scenario, 'scenarios/s1_clear.json'))
                sim.start()
            self._json({'status': 'ok'})

        else:
            super().do_GET()

    def _json(self, data):
        body = json.dumps(data).encode()
        self.send_response(200)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Content-Length', len(body))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        pass  # silence access logs


def simulation_loop():
    while True:
        sim.step()
        time.sleep(0.05)  # 20 Hz


def main():
    port = int(os.environ.get('PORT', 8080))
    is_cloud = os.environ.get('RENDER') or os.environ.get('RAILWAY_ENVIRONMENT')

    print("HomingSim — Flight Data Platform")
    print(f"Port: {port}")

    sim.load_scenario('scenarios/s1_clear.json')
    sim.start()

    threading.Thread(target=simulation_loop, daemon=True).start()

    server = HTTPServer(('0.0.0.0', port), SimHandler)
    print(f"Server ready → http://0.0.0.0:{port}")

    if not is_cloud:
        threading.Thread(
            target=lambda: (time.sleep(1.5), webbrowser.open(f'http://localhost:{port}')),
            daemon=True
        ).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == '__main__':
    main()
