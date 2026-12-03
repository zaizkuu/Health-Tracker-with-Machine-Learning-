"""Start the Health Tracker web app.

    python run.py                 # http://127.0.0.1:5000
    python run.py --host 0.0.0.0  # reachable from your phone on the same Wi-Fi
"""
import argparse

from healthtracker import create_app

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5000)
    parser.add_argument("--debug", action="store_true")
    args = parser.parse_args()
    create_app().run(host=args.host, port=args.port, debug=args.debug)
